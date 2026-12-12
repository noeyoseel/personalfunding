"""share 서비스 비즈니스 흐름: 문구, 공유 기록, 미리보기, 사진 올리기, 마무리 카드, 사진 정리."""
import logging

from app.domain import cleanup_rules, closing_card_rules, photo_rules, preview_rules
from app.domain.closing_card import CardSaveDecision, ClosingCard, FundingPublicSummary
from app.domain.photo import Photo, PhotoPurpose
from app.domain.preview import PreviewMeta

from .models import (
    ActivityLogEntry,
    ClosingCardPhrase,
    ClosingCardPhraseListResponse,
    ClosingCardResponse,
    ClosingCardSaveRequest,
    FundingUnavailableError,
    InviteMessageListResponse,
    PhotoCleanupJobResponse,
    PhotoCleanupOptions,
    PhotoUploadResponse,
    ShareChannel,
    ShareError,
    ShareEventRequest,
    ShareType,
    StorageError,
)
from .ports import (
    ActivityLogPort,
    CdnInvalidationPort,
    ClockPort,
    ClosingCardRepositoryPort,
    ContentSettingsPort,
    FundingQueryPort,
    ImageProcessorPort,
    PhotoRepositoryPort,
    PhotoStoragePort,
    UnitOfWorkPort,
)

logger = logging.getLogger(__name__)

SHARE_EVENT_NAME = "share_sent"  # 공유 기록 이벤트 이름
CARD_EVENT_NAME = "closing_card_saved"  # 카드 저장 기록 이벤트 이름
STEP_WITH_PHOTO, STEP_NO_PHOTO = "with_photo", "no_photo"  # 카드 저장 기록의 "사진 있음/없음" 값
JPEG_CONTENT_TYPE = "image/jpeg"  # 처리된 사진은 항상 JPEG임


class MessageService:
    """미리 써 둔 초대 문구와 인사 문구를 설정값에서 읽어 응답으로 바꿈."""

    def __init__(self, content_settings: ContentSettingsPort):
        self.content_settings = content_settings

    def list_invite_messages(self, occasion: str) -> InviteMessageListResponse:
        """계기별 초대 문구 목록을 돌려줌. 모든 문구에 고정 한 줄이 이미 붙어 있음."""
        return InviteMessageListResponse(occasion=occasion, messages=self.content_settings.invite_messages(occasion))

    def list_closing_card_phrases(self) -> ClosingCardPhraseListResponse:
        """마무리 카드 인사 문구 목록을 돌려줌."""
        return ClosingCardPhraseListResponse(phrases=self.content_settings.closing_card_phrases())


class ShareEventService:
    """공유 기록(지표)을 측정 기록에 한 줄 남김. 펀딩 소유 확인은 하지 않음(지표만 쌓고 다른 데이터를 바꾸지 않음)."""

    def __init__(self, activity_log: ActivityLogPort, clock: ClockPort):
        self.activity_log, self.clock = activity_log, clock

    def record_share_event(self, request: ShareEventRequest) -> None:
        """공유 종류·통로 값을 확인하고 share_sent 기록을 추가함.

        예외: 허용하지 않는 종류·통로면 ShareError("INVALID_SHARE_EVENT", 422).
        회원 ID·이름·연락처·링크는 기록하지 않음.
        """
        self._validate_values(request)
        self.activity_log.append(ActivityLogEntry(
            event_name=SHARE_EVENT_NAME, occurred_at=self.clock.now(), funding_id=str(request.funding_id),
            step=request.share_type, choice=request.channel))

    def _validate_values(self, request: ShareEventRequest) -> None:
        """share_type · channel이 허용 값 목록에 있는지 확인함."""
        if request.share_type not in {item.value for item in ShareType} or \
                request.channel not in {item.value for item in ShareChannel}:
            raise ShareError("INVALID_SHARE_EVENT", "공유 기록 값을 확인해 주세요", 422)


class PreviewService:
    """초대 링크 미리보기(og 메타)를 만듦. 어떤 실패에서도 기본 카드를 돌려주고 오류를 내지 않음."""

    def __init__(self, funding_query: FundingQueryPort, content_settings: ContentSettingsPort,
                 photo_storage: PhotoStoragePort):
        self.funding_query, self.content_settings, self.photo_storage = funding_query, content_settings, photo_storage

    def build_preview(self, invite_token: str) -> PreviewMeta:
        """초대 토큰으로 미리보기 메타를 만듦.

        방법: 형식이 틀리면 funding을 부르지 않고 기본 카드. 정상이면 공개 요약을 조회해 규칙으로 정함.
        선물 사진 주소는 사진 키로 계산한 저장 경로의 CDN 주소임(키 형식이 틀리면 기본 이미지).
        """
        defaults = self.content_settings.preview_defaults()
        fallback = preview_rules.default_meta(defaults.service_name, defaults.description, defaults.default_image_url)
        if not closing_card_rules.is_valid_invite_token(invite_token):
            return fallback
        summary = self._find_summary(invite_token)
        gift_image_url = None
        if summary is not None and summary.photo_key and photo_rules.is_valid_photo_key(summary.photo_key):
            gift_image_url = self.photo_storage.public_url(photo_rules.storage_path_for(summary.photo_key))
        return preview_rules.decide_meta(summary, defaults.description, gift_image_url, fallback)

    def _find_summary(self, invite_token: str) -> FundingPublicSummary | None:
        """공개 요약을 조회함. 없음·조회 실패는 모두 None(기본 카드)으로 처리함."""
        try:
            return self.funding_query.get_public_summary_by_invite_token(invite_token)
        except FundingUnavailableError:
            logger.warning("미리보기용 공개 요약 조회 실패, 기본 카드로 응답함")
            return None


class PhotoService:
    """사진을 메모리에서 처리해 저장하고 메타를 남김. 원본은 저장하지 않음(NFR-23)."""

    def __init__(self, image_processor: ImageProcessorPort, photo_storage: PhotoStoragePort,
                 photos: PhotoRepositoryPort, clock: ClockPort):
        self.image_processor, self.photo_storage, self.photos, self.clock = (
            image_processor, photo_storage, photos, clock)

    def upload_photo(self, member_id: str, purpose: str, content: bytes) -> PhotoUploadResponse:
        """사진 1장을 처리·저장하고 사진 키와 CDN 주소를 돌려줌.

        방법: 처리 → 메타 만들기 → 객체 저장 → 메타 저장 순서. 메타 저장이 실패하면 방금 쓴 객체를 지우고(최선 노력)
        예외를 그대로 올림.
        예외: purpose가 GIFT·PURCHASE가 아니면 ShareError("INVALID_PHOTO_REQUEST", 422),
              처리 실패는 ShareError("UNSUPPORTED_PHOTO", 422), 저장소 실패는 StorageError.
        """
        try:
            photo_purpose = PhotoPurpose(purpose)
        except ValueError as error:
            raise ShareError("INVALID_PHOTO_REQUEST", "사진 1장을 골라 주세요", 422) from error
        image = self.image_processor.process(content)
        photo = photo_rules.new_photo(member_id, photo_purpose, image, self.clock.now())
        self.photo_storage.put(photo.storage_path, image.content, JPEG_CONTENT_TYPE)
        try:
            self.photos.add(photo)
        except Exception:
            self._discard_object(photo.storage_path)
            raise
        return PhotoUploadResponse(photo_key=photo.photo_key, url=self.photo_storage.public_url(photo.storage_path),
                                   width=photo.width, height=photo.height)

    def _discard_object(self, storage_path: str) -> None:
        """메타 저장 실패 때 방금 쓴 객체를 지움(최선 노력). 지우기 실패는 경고만 남기고 원래 오류를 우선함."""
        try:
            self.photo_storage.delete(storage_path)
        except StorageError:
            logger.warning("메타 저장 실패 뒤 객체 정리 실패, 저장소 수명 규칙이 정리함")


class ClosingCardService:
    """마무리 카드 저장·조회. 금액·계좌·친구 이름은 다루지 않음(NFR-10)."""

    def __init__(self, content_settings: ContentSettingsPort, funding_query: FundingQueryPort,
                 photos: PhotoRepositoryPort, cards: ClosingCardRepositoryPort, photo_storage: PhotoStoragePort,
                 activity_log: ActivityLogPort, unit_of_work: UnitOfWorkPort, clock: ClockPort):
        self.content_settings, self.funding_query, self.photos, self.cards = (
            content_settings, funding_query, photos, cards)
        self.photo_storage, self.activity_log, self.unit_of_work, self.clock = (
            photo_storage, activity_log, unit_of_work, clock)

    def save_closing_card(self, member_id: str, funding_id: str,
                          request: ClosingCardSaveRequest) -> ClosingCardResponse:
        """마무리 카드를 만들거나 덮어씀.

        방법: 문구 확인 → 펀딩 상태·소유 확인(S2) → 사진 확인 → 카드·사진 연결·측정 기록을 한 트랜잭션으로 저장.
        예외: INVALID_PHRASE(422), FUNDING_NOT_FOUND(404), FUNDING_UNAVAILABLE(503), FORBIDDEN(403),
              FUNDING_NOT_CLOSED(409), INVALID_PHOTO_KEY(422).
        """
        if request.phrase_id not in {phrase.phrase_id for phrase in self.content_settings.closing_card_phrases()}:
            raise ShareError("INVALID_PHRASE", "인사 문구를 다시 골라 주세요", 422)
        summary = self._load_summary(funding_id)
        decision = closing_card_rules.decide_can_save(member_id, summary)
        if decision is CardSaveDecision.NOT_OWNER:
            raise ShareError("FORBIDDEN", "내 펀딩에서만 만들 수 있어요", 403)
        if decision is CardSaveDecision.NOT_CLOSED:
            raise ShareError("FUNDING_NOT_CLOSED", "모으기가 끝난 뒤에 만들 수 있어요", 409)
        self._check_photo(request.photo_key, member_id)
        if summary.invite_token is None:
            raise ShareError("FUNDING_UNAVAILABLE", "잠시 뒤 다시 시도해 주세요", 503)
        card = closing_card_rules.build_card(member_id, summary, request.phrase_id, request.photo_key,
                                             self.clock.now())
        self._store_card(card)
        return self._to_response(card)

    def get_closing_card_by_invitation(self, invite_token: str) -> ClosingCardResponse | None:
        """친구가 초대 링크로 카드를 조회함. funding을 부르지 않고 저장된 토큰 해시로 share 안에서 끝냄.

        반환값: 형식 불량·카드 없음(아직 만들지 않음, 펀딩 삭제로 정리됨)·인사 문구가 설정에서 사라진 경우 None.
        """
        if not closing_card_rules.is_valid_invite_token(invite_token):
            return None
        card = self.cards.find_by_invite_token_hash(closing_card_rules.hash_invite_token(invite_token))
        if card is None or not self._phrase_text(card.phrase_id):
            return None
        return self._to_response(card)

    def _load_summary(self, funding_id: str) -> FundingPublicSummary:
        """공개 요약을 조회함. 없으면 FUNDING_NOT_FOUND(404), 조회 실패면 FUNDING_UNAVAILABLE(503)."""
        try:
            summary = self.funding_query.get_public_summary_by_funding_id(funding_id)
        except FundingUnavailableError as error:
            raise ShareError("FUNDING_UNAVAILABLE", "잠시 뒤 다시 시도해 주세요", 503) from error
        if summary is None:
            raise ShareError("FUNDING_NOT_FOUND", "펀딩을 찾을 수 없어요", 404)
        return summary

    def _check_photo(self, photo_key: str | None, member_id: str) -> None:
        """사진 키가 있으면 본인이 올린 PURCHASE 사진인지 확인함. 아니면 INVALID_PHOTO_KEY(422)."""
        if photo_key is None:
            return
        if not photo_rules.is_usable_for_card(self.photos.find_by_key(photo_key), member_id):
            raise ShareError("INVALID_PHOTO_KEY", "사진을 다시 올려 주세요", 422)

    def _store_card(self, card: ClosingCard) -> None:
        """카드 저장, 새 사진 연결, 바뀐 이전 사진 연결 해제, 측정 기록을 한 트랜잭션으로 처리함."""
        now = self.clock.now()
        self.unit_of_work.begin()
        try:
            previous_photo_key = self.cards.upsert(card)
            if card.photo_key is not None:
                self.photos.link_to_funding(card.photo_key, card.funding_id, now)
            if previous_photo_key is not None and previous_photo_key != card.photo_key:
                self.photos.unlink(previous_photo_key)  # 연결이 풀린 이전 사진은 사진 정리 주기 작업이 지움
            self.activity_log.append(ActivityLogEntry(
                event_name=CARD_EVENT_NAME, occurred_at=now, funding_id=card.funding_id,
                step=STEP_WITH_PHOTO if card.photo_key else STEP_NO_PHOTO, choice=card.phrase_id))
            self.unit_of_work.commit()
        except Exception:
            self.unit_of_work.rollback()
            raise

    def _phrase_text(self, phrase_id: str) -> str:
        """문구 ID의 본문을 설정에서 찾음. 설정에 없으면 빈 문자열."""
        phrases: dict[str, ClosingCardPhrase] = {p.phrase_id: p for p in self.content_settings.closing_card_phrases()}
        phrase = phrases.get(phrase_id)
        return phrase.text if phrase else ""

    def _to_response(self, card: ClosingCard) -> ClosingCardResponse:
        """카드를 응답으로 바꿈. 문구 본문은 설정값에서 문구 ID로 찾음."""
        photo_url = None
        if card.photo_key:
            photo_url = self.photo_storage.public_url(photo_rules.storage_path_for(card.photo_key))
        return ClosingCardResponse(
            phrase=self._phrase_text(card.phrase_id), extra_line=closing_card_rules.extra_line(card),
            photo_url=photo_url, survey_url=self.content_settings.survey_url())


class PhotoCleanupService:
    """쓰이지 않은 사진, 삭제된 펀딩의 사진·카드를 정리하는 주기 작업 흐름.

    행 잠금을 처리가 끝날 때까지 유지하려고 UnitOfWorkPort를 주입받음(클래스 설계서에 없던 포트, 결과 문서에 기록).
    """

    def __init__(self, photos: PhotoRepositoryPort, cards: ClosingCardRepositoryPort, funding_query: FundingQueryPort,
                 photo_storage: PhotoStoragePort, cdn: CdnInvalidationPort, unit_of_work: UnitOfWorkPort,
                 clock: ClockPort):
        self.photos, self.cards, self.funding_query = photos, cards, funding_query
        self.photo_storage, self.cdn, self.unit_of_work, self.clock = photo_storage, cdn, unit_of_work, clock

    def cleanup_photos(self, options: PhotoCleanupOptions) -> PhotoCleanupJobResponse:
        """정리 대상을 모아 funding에 일괄 확인한 뒤 카드 1건·사진 1장 단위로 독립해서 지움.

        방법: 한 트랜잭션 안에서 행을 잠그고 끝까지 처리해, 겹쳐 실행돼도 같은 건을 두 번 처리하지 않음.
        funding 확인이 실패하면 아무것도 지우지 않고 skipped=True로 끝남. 대상이 하나도 없으면 funding을 부르지 않음.
        """
        self.unit_of_work.begin()
        try:
            response = self._run(options)
            self.unit_of_work.commit()
        except Exception:
            self.unit_of_work.rollback()
            raise
        return response

    def _run(self, options: PhotoCleanupOptions) -> PhotoCleanupJobResponse:
        """트랜잭션 안에서 대상 수집 → 확인 → 삭제를 수행함."""
        photos = self._collect_photos(options.batch_size)
        card_ids = self._collect_card_ids(options.batch_size)
        if not photos and not card_ids:
            return PhotoCleanupJobResponse(deleted_cards=0, deleted_photos=0, failed=0, skipped=False)
        try:
            result = self.funding_query.get_photo_key_status([p.photo_key for p in photos], card_ids)
        except FundingUnavailableError:
            logger.warning("funding 확인 실패, 이번 주기는 아무것도 지우지 않음")
            return PhotoCleanupJobResponse(deleted_cards=0, deleted_photos=0, failed=0, skipped=True)
        plan = cleanup_rules.select_targets(photos, card_ids, result, self.clock.now(), options.unlinked_grace_hours)
        deleted_cards = self._delete_cards(plan.card_funding_ids)
        deleted_paths, failed = self._delete_photos(plan.photos)
        if deleted_paths and not self.cdn.invalidate(deleted_paths):
            logger.warning("CDN 캐시 무효화 실패, 캐시 만료 뒤 사라짐")
        return PhotoCleanupJobResponse(deleted_cards=deleted_cards, deleted_photos=len(deleted_paths),
                                       failed=failed, skipped=False)

    def _collect_photos(self, batch_size: int) -> list[Photo]:
        """사진 메타를 키 순서로 묶음씩 끝까지 읽음. 묶음이 batch_size보다 작으면 마지막임."""
        collected: list[Photo] = []
        after_key: str | None = None
        while True:
            batch = self.photos.lock_active_batch(after_key, batch_size)
            collected.extend(batch)
            if len(batch) < batch_size:
                return collected
            after_key = batch[-1].photo_key

    def _collect_card_ids(self, batch_size: int) -> list[str]:
        """카드의 펀딩 ID를 순서대로 묶음씩 끝까지 읽음."""
        collected: list[str] = []
        after_id: str | None = None
        while True:
            batch = self.cards.list_funding_ids(after_id, batch_size)
            collected.extend(batch)
            if len(batch) < batch_size:
                return collected
            after_id = batch[-1]

    def _delete_cards(self, funding_ids: list[str]) -> int:
        """카드를 1건씩 지우고 지운 수를 돌려줌."""
        for funding_id in funding_ids:
            self.cards.delete(funding_id)
        return len(funding_ids)

    def _delete_photos(self, photos: list[Photo]) -> tuple[list[str], int]:
        """사진을 1장씩 지움: 객체 삭제 성공이면 메타도 지우고, 실패하면 메타를 남겨 다음 주기에 다시 시도함.

        반환값: 지운 사진의 저장 경로 목록과 실패 수. 경고 로그에는 사진 키만 남김.
        """
        deleted_paths: list[str] = []
        failed = 0
        for photo in photos:
            try:
                self.photo_storage.delete(photo.storage_path)
            except StorageError:
                logger.warning("사진 객체 삭제 실패, 다음 주기에 다시 시도함 photo_key=%s", photo.photo_key)
                failed += 1
                continue
            self.photos.delete(photo.photo_key)
            deleted_paths.append(photo.storage_path)
        return deleted_paths, failed
