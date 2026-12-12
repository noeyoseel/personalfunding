"""서비스 테스트용 가짜 포트 모음. 포트를 상속하지 않고 메서드 모양만 맞추며 호출 기록을 남김."""
from datetime import UTC, datetime, timedelta

from app.application.models import (
    ClosingCardPhrase,
    FundingUnavailableError,
    InviteMessage,
    PreviewDefaults,
    ShareError,
    StorageError,
)
from app.domain.cleanup import PhotoKeyStatusResult
from app.domain.closing_card import ClosingCard, FundingPublicSummary
from app.domain.photo import Photo, PhotoPurpose, ProcessedImage

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
MEMBER_ID = "3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11"
OTHER_MEMBER_ID = "9a8b7c6d-1111-4222-8333-444455556666"
FUNDING_ID = "7c1d2e3f-0a1b-4c2d-8e3f-4a5b6c7d8e9f"
INVITE_TOKEN = "k7Qm2xLp9RtV4bNc8sWe1a"  # 22자
PHOTO_KEY = "p7Qm2xLp9RtV4bNc8sWe1aPh"
SURVEY_URL = "https://survey.test/friend"
CDN = "http://cdn.test"
FIXED_LINE = "못 보태도 괜찮아, 마음만으로도 고마워"


def make_summary(**changes) -> FundingPublicSummary:
    """시험용 공개 요약. 기본은 주인공 본인의 마감된 펀딩."""
    values = dict(funding_id=FUNDING_ID, owner_member_id=MEMBER_ID, invite_token=INVITE_TOKEN, gift_name="무선 이어폰",
                  photo_key=PHOTO_KEY, status="CLOSED_GOAL", applied_rule=None)
    values.update(changes)
    return FundingPublicSummary(**values)


def make_photo(photo_key=PHOTO_KEY, purpose=PhotoPurpose.PURCHASE, owner=MEMBER_ID, uploaded_at=NOW,
               funding_id=None) -> Photo:
    """시험용 사진 메타."""
    return Photo(photo_key=photo_key, storage_path=f"photos/{photo_key}.jpg", owner_member_id=owner, purpose=purpose,
                 width=800, height=600, byte_size=1000, uploaded_at=uploaded_at, funding_id=funding_id,
                 linked_at=uploaded_at if funding_id else None)


class FakeClock:
    def now(self):
        return NOW


class FakeContent:
    def __init__(self, error=None, survey_url=SURVEY_URL):
        self.error, self._survey_url = error, survey_url

    def invite_messages(self, occasion):
        if self.error:
            raise self.error
        return [InviteMessage(message_id="INV-1", kind="INVITE", text="같이 채워 줄래?", fixed_line=FIXED_LINE)]

    def closing_card_phrases(self):
        return [ClosingCardPhrase(phrase_id="THX-01", text="고마워"),
                ClosingCardPhrase(phrase_id="THX-02", text="최고")]

    def survey_url(self):
        return self._survey_url

    def preview_defaults(self):
        return PreviewDefaults("wishmoa", "생일 선물을 함께 마련해요", f"{CDN}/defaults/og.png")


class FakeFunding:
    def __init__(self, summary=None, error=None, status_result=None):
        self.summary, self.error = summary, error
        self.status_result = status_result or PhotoKeyStatusResult()
        self.calls = []

    def get_public_summary_by_funding_id(self, funding_id):
        self.calls.append(("by_id", funding_id))
        if self.error:
            raise self.error
        return self.summary

    def get_public_summary_by_invite_token(self, invite_token):
        self.calls.append(("by_token", invite_token))
        if self.error:
            raise self.error
        return self.summary

    def get_photo_key_status(self, photo_keys, funding_ids):
        self.calls.append(("status", list(photo_keys), list(funding_ids)))
        if self.error:
            raise self.error
        return self.status_result


class FakePhotos:
    def __init__(self, photos=None, add_error=None):
        self.items = {p.photo_key: p for p in (photos or [])}
        self.add_error, self.calls = add_error, []

    def add(self, photo):
        self.calls.append(("add", photo.photo_key))
        if self.add_error:
            raise self.add_error
        self.items[photo.photo_key] = photo

    def find_by_key(self, photo_key):
        return self.items.get(photo_key)

    def link_to_funding(self, photo_key, funding_id, linked_at):
        self.calls.append(("link", photo_key, funding_id))

    def unlink(self, photo_key):
        self.calls.append(("unlink", photo_key))

    def lock_active_batch(self, after_key, limit):
        self.calls.append(("lock", after_key, limit))
        keys = sorted(k for k in self.items if after_key is None or k > after_key)
        return [self.items[k] for k in keys[:limit]]

    def delete(self, photo_key):
        self.calls.append(("delete", photo_key))
        self.items.pop(photo_key, None)


class FakeCards:
    def __init__(self, cards=None, previous_photo_key=None):
        self.items = {c.funding_id: c for c in (cards or [])}
        self.previous_photo_key, self.calls = previous_photo_key, []

    def upsert(self, card):
        self.calls.append(("upsert", card.funding_id))
        self.items[card.funding_id] = card
        return self.previous_photo_key

    def find_by_invite_token_hash(self, invite_token_hash):
        return next((c for c in self.items.values() if c.invite_token_hash == invite_token_hash), None)

    def list_funding_ids(self, after_id, limit):
        ids = sorted(i for i in self.items if after_id is None or i > after_id)
        return ids[:limit]

    def delete(self, funding_id):
        self.calls.append(("delete", funding_id))
        self.items.pop(funding_id, None)


class FakeStorage:
    def __init__(self, put_error=None, delete_failures=()):
        self.put_error, self.delete_failures, self.calls = put_error, set(delete_failures), []

    def put(self, storage_path, content, content_type):
        self.calls.append(("put", storage_path, content_type))
        if self.put_error:
            raise self.put_error

    def delete(self, storage_path):
        self.calls.append(("delete", storage_path))
        if storage_path in self.delete_failures:
            raise StorageError("실패")

    def public_url(self, storage_path):
        return f"{CDN}/{storage_path}"


class FakeProcessor:
    def __init__(self, error=None):
        self.error, self.calls = error, []

    def process(self, content):
        self.calls.append(len(content))
        if self.error:
            raise self.error
        return ProcessedImage(content=b"jpeg-bytes", width=800, height=600, byte_size=10)


class FakeCdn:
    def __init__(self, result=True):
        self.result, self.calls = result, []

    def invalidate(self, storage_paths):
        self.calls.append(list(storage_paths))
        return self.result


class FakeActivityLog:
    def __init__(self, error=None):
        self.entries, self.error = [], error

    def append(self, entry):
        if self.error:
            raise self.error
        self.entries.append(entry)


class FakeUnitOfWork:
    def __init__(self):
        self.events = []

    def begin(self):
        self.events.append("begin")

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")


def make_card(funding_id=FUNDING_ID, photo_key=None, invite_token=INVITE_TOKEN, phrase_id="THX-01",
              has_extra_line=False) -> ClosingCard:
    """시험용 카드. 초대 토큰은 해시로 바꿔 담음."""
    from app.domain.closing_card_rules import hash_invite_token

    return ClosingCard(funding_id=funding_id, owner_member_id=MEMBER_ID, phrase_id=phrase_id,
                       has_extra_line=has_extra_line, photo_key=photo_key,
                       invite_token_hash=hash_invite_token(invite_token), saved_at=NOW)


__all__ = ["timedelta", "FundingUnavailableError", "ShareError"]
