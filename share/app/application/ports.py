"""share 서비스 포트(Protocol + abstractmethod). 구현체는 바깥 계층이 제공함."""
from abc import abstractmethod
from datetime import datetime
from typing import Protocol

from app.domain.cleanup import PhotoKeyStatusResult
from app.domain.closing_card import ClosingCard, FundingPublicSummary
from app.domain.photo import Photo, ProcessedImage

from .models import ActivityLogEntry, ClosingCardPhrase, InviteMessage, PreviewDefaults


class ContentSettingsPort(Protocol):
    """사람이 미리 써 둔 문구 설정값 조회 계약(AI 없음)."""

    @abstractmethod
    def invite_messages(self, occasion: str) -> list[InviteMessage]:
        """초대 문구를 반환함.

        인자: occasion은 BIRTHDAY만 옴(요청 모델에서 검증).
        반환값: 초대 문구 2 ~ 3개와 INVITE_DELEGATE 문구. 모두 fixed_line을 가짐.
        예외: 설정을 읽지 못하면 예외를 전파함.
        부수효과: 없음. 메모리에 짧게 보관한 뒤 다시 읽음.
        """

    @abstractmethod
    def closing_card_phrases(self) -> list[ClosingCardPhrase]:
        """마무리 카드 인사 문구 목록을 반환함. 예외·부수효과는 invite_messages와 같음."""

    @abstractmethod
    def survey_url(self) -> str:
        """친구용 서비스 밖 사후 설문지 주소를 반환함."""

    @abstractmethod
    def preview_defaults(self) -> PreviewDefaults:
        """기본 카드의 서비스 이름·설명·기본 이미지 주소를 반환함."""


class FundingQueryPort(Protocol):
    """funding 공개 요약·사진 참조 조회 계약(S2). 시간 제한 2초, 재시도 1회는 구현체가 지킴."""

    @abstractmethod
    def get_public_summary_by_funding_id(self, funding_id: str) -> FundingPublicSummary | None:
        """펀딩 ID로 공개 요약을 조회함.

        반환값: funding가 404를 주면 None.
        예외: 재시도 뒤에도 실패하거나 5xx면 FundingUnavailableError.
        """

    @abstractmethod
    def get_public_summary_by_invite_token(self, invite_token: str) -> FundingPublicSummary | None:
        """초대 토큰으로 공개 요약을 조회함. 반환값·예외는 get_public_summary_by_funding_id와 같음."""

    @abstractmethod
    def get_photo_key_status(self, photo_keys: list[str], funding_ids: list[str]) -> PhotoKeyStatusResult:
        """사진 키의 참조 상태와 펀딩의 존재 여부를 한꺼번에 확인함.

        인자: photo_keys · funding_ids는 각각 0 ~ 500개 이상도 받으며 구현체가 500개 이하로 나눠 보냄.
              둘 다 비면 호출하지 않고 빈 결과를 반환함.
        예외: 실패하면 FundingUnavailableError(호출한 서비스가 이번 주기를 건너뜀).
        부수효과: 없음(읽기 전용).
        """


class PhotoRepositoryPort(Protocol):
    """사진 메타(키·올린 회원·용도·크기·업로드 시각·연결 펀딩) 저장소 계약."""

    @abstractmethod
    def add(self, photo: Photo) -> None:
        """사진 메타 1건을 추가함."""

    @abstractmethod
    def find_by_key(self, photo_key: str) -> Photo | None:
        """사진 키로 1건을 조회함. 없으면 None. 읽기 전용."""

    @abstractmethod
    def link_to_funding(self, photo_key: str, funding_id: str, linked_at: datetime) -> None:
        """사진을 펀딩(마무리 카드)에 연결함. 대상이 없으면 무시함.

        전제: 마무리 카드 저장에서는 UnitOfWorkPort 트랜잭션 안에서 호출함.
        """

    @abstractmethod
    def unlink(self, photo_key: str) -> None:
        """사진의 펀딩 연결을 풂. 대상이 없으면 무시함."""

    @abstractmethod
    def lock_active_batch(self, after_key: str | None, limit: int) -> list[Photo]:
        """after_key보다 큰 사진 키부터 키 순서로 최대 limit건을 읽고 행을 잠금.

        인자: after_key가 None이면 처음부터 읽음.
        부수효과: 다른 실행이 잠근 행은 건너뜀. 잠금은 호출한 트랜잭션이 끝날 때까지 유지됨.
        """

    @abstractmethod
    def delete(self, photo_key: str) -> None:
        """사진 메타 1건을 지움. 없어도 오류 없음."""


class ClosingCardRepositoryPort(Protocol):
    """펀딩 1개당 마무리 카드 1장 저장소 계약."""

    @abstractmethod
    def upsert(self, card: ClosingCard) -> str | None:
        """카드를 추가하거나 덮어씀(같은 내용 반복 저장도 멱등).

        전제: UnitOfWorkPort 트랜잭션 안에서 호출함.
        반환값: 덮어쓴 이전 카드의 사진 키. 이전 카드나 사진이 없으면 None.
        """

    @abstractmethod
    def find_by_invite_token_hash(self, invite_token_hash: str) -> ClosingCard | None:
        """초대 토큰 해시로 카드를 조회함. 없으면 None. 읽기 전용."""

    @abstractmethod
    def list_funding_ids(self, after_id: str | None, limit: int) -> list[str]:
        """after_id보다 큰 카드의 펀딩 ID를 순서대로 최대 limit건 반환함(읽기 전용)."""

    @abstractmethod
    def delete(self, funding_id: str) -> None:
        """카드 1건을 지움. 없어도 오류 없음."""


class PhotoStoragePort(Protocol):
    """처리된 사진 객체 저장소 계약. 원본은 저장하지 않음."""

    @abstractmethod
    def put(self, storage_path: str, content: bytes, content_type: str) -> None:
        """객체 1개를 씀.

        전제: content는 사진 처리를 거친 JPEG임.
        예외: 시간 제한·재시도 뒤에도 실패하면 StorageError.
        """

    @abstractmethod
    def delete(self, storage_path: str) -> None:
        """객체 1개를 지움. 없어도 성공. 실패하면 StorageError."""

    @abstractmethod
    def public_url(self, storage_path: str) -> str:
        """저장 경로를 CDN 주소로 바꿈. 부수효과 없음."""


class ImageProcessorPort(Protocol):
    """사진을 메모리에서만 처리하는 계약."""

    @abstractmethod
    def process(self, content: bytes) -> ProcessedImage:
        """사진을 정리한 새 JPEG를 만듦.

        방법: 촬영 방향 반영, EXIF·XMP·IPTC 등 숨은 정보 제거, 긴 변 줄임, 정해진 품질로 다시 인코딩함.
        반환값: 새 JPEG 바이트와 가로·세로·바이트 수.
        예외: 실제 형식 불일치·깨진 파일·처리 시간 초과면 ShareError("UNSUPPORTED_PHOTO", 422).
        부수효과: 없음. 디스크·로그에 바이트를 남기지 않음.
        """


class CdnInvalidationPort(Protocol):
    """지운 사진 경로의 CDN 캐시 무효화 계약."""

    @abstractmethod
    def invalidate(self, storage_paths: list[str]) -> bool:
        """경로 목록을 1회 요청으로 무효화함.

        반환값: 접수되면 True, 실패하면 False(예외 없음). 실패해도 캐시 만료 뒤에는 사라짐.
        """


class ActivityLogPort(Protocol):
    """측정 기록 추가 전용 계약(NFR-21)."""

    @abstractmethod
    def append(self, entry: ActivityLogEntry) -> None:
        """측정 기록 1줄을 추가함. 실패하면 예외를 전파함."""


class UnitOfWorkPort(Protocol):
    """여러 저장소 변경을 한 트랜잭션으로 묶는 계약."""

    @abstractmethod
    def begin(self) -> None:
        """트랜잭션을 시작함. 이후 저장소 호출은 같은 트랜잭션에 참여함."""

    @abstractmethod
    def commit(self) -> None:
        """트랜잭션을 확정함. 실패하면 예외를 전파함."""

    @abstractmethod
    def rollback(self) -> None:
        """트랜잭션을 되돌림. 반복 호출해도 오류 없음."""


class ClockPort(Protocol):
    """현재 UTC 시각 계약."""

    @abstractmethod
    def now(self) -> datetime:
        """현재 UTC 시각(타임존 포함)을 반환함. 예외·부수효과 없음."""
