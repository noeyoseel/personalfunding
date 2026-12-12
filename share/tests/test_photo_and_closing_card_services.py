"""사진 올리기·마무리 카드 서비스 테스트."""
import pytest

from app.application.models import ClosingCardSaveRequest, FundingUnavailableError, ShareError, StorageError
from app.application.services import ClosingCardService, PhotoService
from app.domain.closing_card_rules import EXTRA_LINE_SWITCH_GIFT, hash_invite_token
from app.domain.photo import PhotoPurpose
from tests.fakes import (
    CDN,
    FUNDING_ID,
    INVITE_TOKEN,
    MEMBER_ID,
    OTHER_MEMBER_ID,
    PHOTO_KEY,
    SURVEY_URL,
    FakeActivityLog,
    FakeCards,
    FakeClock,
    FakeContent,
    FakeFunding,
    FakePhotos,
    FakeProcessor,
    FakeStorage,
    FakeUnitOfWork,
    make_card,
    make_photo,
    make_summary,
)


def make_photo_service(processor=None, storage=None, photos=None):
    return PhotoService(processor or FakeProcessor(), storage or FakeStorage(), photos or FakePhotos(), FakeClock())


def test_upload_processes_stores_object_then_metadata():
    storage, photos = FakeStorage(), FakePhotos()
    response = make_photo_service(storage=storage, photos=photos).upload_photo(MEMBER_ID, "GIFT", b"raw")
    saved = photos.items[response.photo_key]
    assert (response.width, response.height, saved.purpose, saved.owner_member_id) == (800, 600, PhotoPurpose.GIFT,
                                                                                         MEMBER_ID)
    assert response.url == f"{CDN}/photos/{response.photo_key}.jpg"
    assert storage.calls == [("put", f"photos/{response.photo_key}.jpg", "image/jpeg")]


@pytest.mark.parametrize("purpose", ["", "gift", "OTHER", "PURCHASE "])
def test_invalid_purpose_is_rejected_before_processing(purpose):
    processor = FakeProcessor()
    with pytest.raises(ShareError) as caught:
        make_photo_service(processor=processor).upload_photo(MEMBER_ID, purpose, b"raw")
    assert caught.value.code == "INVALID_PHOTO_REQUEST" and processor.calls == []


def test_processing_failure_stores_nothing():
    storage, photos = FakeStorage(), FakePhotos()
    error = ShareError("UNSUPPORTED_PHOTO", "다른 사진", 422)
    with pytest.raises(ShareError):
        make_photo_service(FakeProcessor(error), storage, photos).upload_photo(MEMBER_ID, "GIFT", b"raw")
    assert storage.calls == [] and photos.items == {}


def test_storage_failure_propagates_and_saves_no_metadata():
    photos = FakePhotos()
    with pytest.raises(StorageError):
        make_photo_service(storage=FakeStorage(put_error=StorageError("down")), photos=photos) \
            .upload_photo(MEMBER_ID, "GIFT", b"raw")
    assert photos.items == {}


def test_metadata_failure_discards_object_and_reraises():
    storage = FakeStorage()
    with pytest.raises(RuntimeError):
        make_photo_service(storage=storage, photos=FakePhotos(add_error=RuntimeError("db"))) \
            .upload_photo(MEMBER_ID, "GIFT", b"raw")
    assert [c[0] for c in storage.calls] == ["put", "delete"]


def test_metadata_failure_still_reraises_original_when_discard_also_fails():
    storage = FakeStorage()
    storage.delete = lambda path: (_ for _ in ()).throw(StorageError("x"))  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        make_photo_service(storage=storage, photos=FakePhotos(add_error=RuntimeError("db"))) \
            .upload_photo(MEMBER_ID, "GIFT", b"raw")


class CardEnv:
    def __init__(self, summary=None, funding_error=None, photos=None, cards=None, log_error=None):
        self.funding = FakeFunding(summary if summary is not None else make_summary(), funding_error)
        self.photos, self.cards = photos or FakePhotos([make_photo()]), cards or FakeCards()
        self.log, self.uow = FakeActivityLog(log_error), FakeUnitOfWork()
        self.service = ClosingCardService(FakeContent(), self.funding, self.photos, self.cards, FakeStorage(),
                                          self.log, self.uow, FakeClock())

    def save(self, phrase="THX-01", photo_key=None, member=MEMBER_ID):
        return self.service.save_closing_card(member, FUNDING_ID, ClosingCardSaveRequest(phrase_id=phrase,
                                                                                            photo_key=photo_key))


def code_of(call):
    with pytest.raises(ShareError) as caught:
        call()
    return caught.value.code, caught.value.status_code


def test_unknown_phrase_is_rejected_before_calling_funding():
    env = CardEnv()
    assert code_of(lambda: env.save("NOPE")) == ("INVALID_PHRASE", 422) and env.funding.calls == []


def test_funding_unavailable_and_not_found():
    assert code_of(lambda: CardEnv(funding_error=FundingUnavailableError("t")).save()) == ("FUNDING_UNAVAILABLE", 503)
    env = CardEnv(summary=None)
    env.funding.summary = None
    assert code_of(env.save) == ("FUNDING_NOT_FOUND", 404)


def test_other_member_forbidden_and_open_funding_conflict():
    assert code_of(lambda: CardEnv().save(member=OTHER_MEMBER_ID)) == ("FORBIDDEN", 403)
    assert code_of(lambda: CardEnv(summary=make_summary(status="OPEN")).save()) == ("FUNDING_NOT_CLOSED", 409)


def test_save_without_photo_returns_card_with_survey_url_and_logs_no_photo():
    env = CardEnv()
    response = env.save()
    assert (response.phrase, response.extra_line, response.photo_url, response.survey_url) == ("고마워", None, None,
                                                                                               SURVEY_URL)
    assert env.cards.items[FUNDING_ID].invite_token_hash == hash_invite_token(INVITE_TOKEN)
    assert [(e.event_name, e.step, e.choice) for e in env.log.entries] == [("closing_card_saved", "no_photo", "THX-01")]
    assert env.uow.events == ["begin", "commit"]


def test_switch_gift_rule_adds_extra_line():
    assert CardEnv(summary=make_summary(applied_rule="SWITCH_GIFT")).save().extra_line == EXTRA_LINE_SWITCH_GIFT


def test_save_with_photo_links_it_and_returns_photo_url():
    env = CardEnv()
    response = env.save(photo_key=PHOTO_KEY)
    assert response.photo_url == f"{CDN}/photos/{PHOTO_KEY}.jpg"
    assert ("link", PHOTO_KEY, FUNDING_ID) in env.photos.calls and env.log.entries[0].step == "with_photo"


@pytest.mark.parametrize("photos", [
    FakePhotos(), FakePhotos([make_photo(owner=OTHER_MEMBER_ID)]), FakePhotos([make_photo(purpose=PhotoPurpose.GIFT)]),
])
def test_invalid_photo_key_cases(photos):
    env = CardEnv(photos=photos)
    assert code_of(lambda: env.save(photo_key=PHOTO_KEY)) == ("INVALID_PHOTO_KEY", 422) and env.cards.items == {}


def test_replacing_photo_unlinks_previous_but_same_photo_is_kept():
    other_key = "q7Qm2xLp9RtV4bNc8sWe1aPh"
    env = CardEnv(photos=FakePhotos([make_photo(), make_photo(other_key)]),
                  cards=FakeCards(previous_photo_key=other_key))
    env.save(photo_key=PHOTO_KEY)
    assert ("unlink", other_key) in env.photos.calls
    same = CardEnv(cards=FakeCards(previous_photo_key=PHOTO_KEY))
    same.save(photo_key=PHOTO_KEY)
    assert not any(c[0] == "unlink" for c in same.photos.calls)


def test_removing_photo_unlinks_previous():
    env = CardEnv(cards=FakeCards(previous_photo_key=PHOTO_KEY))
    env.save()
    assert ("unlink", PHOTO_KEY) in env.photos.calls


def test_transaction_failure_rolls_back_and_reraises():
    env = CardEnv(log_error=RuntimeError("log down"))
    with pytest.raises(RuntimeError):
        env.save()
    assert env.uow.events == ["begin", "rollback"]


def test_saving_twice_is_idempotent():
    env = CardEnv()
    env.save()
    env.save()
    assert len(env.cards.items) == 1


def test_closed_funding_without_invite_token_is_unavailable():
    assert code_of(lambda: CardEnv(summary=make_summary(invite_token=None)).save()) == ("FUNDING_UNAVAILABLE", 503)


def test_get_by_invitation_variants():
    cards = FakeCards([make_card(photo_key=PHOTO_KEY, has_extra_line=True)])
    service = ClosingCardService(FakeContent(), FakeFunding(), FakePhotos(), cards, FakeStorage(), FakeActivityLog(),
                                 FakeUnitOfWork(), FakeClock())
    found = service.get_closing_card_by_invitation(INVITE_TOKEN)
    assert (found.phrase, found.extra_line, found.photo_url) == ("고마워", EXTRA_LINE_SWITCH_GIFT,
                                                                f"{CDN}/photos/{PHOTO_KEY}.jpg")
    assert service.get_closing_card_by_invitation("<bad>") is None
    assert service.get_closing_card_by_invitation("z" * 22) is None
    assert service.cards.items and FakeFunding().calls == []  # funding 호출 없음


def test_get_by_invitation_with_phrase_removed_from_settings_is_not_found():
    cards = FakeCards([make_card(phrase_id="REMOVED")])
    service = ClosingCardService(FakeContent(), FakeFunding(), FakePhotos(), cards, FakeStorage(), FakeActivityLog(),
                                 FakeUnitOfWork(), FakeClock())
    assert service.get_closing_card_by_invitation(INVITE_TOKEN) is None
