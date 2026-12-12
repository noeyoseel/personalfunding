"""사진·카드 정리 서비스 테스트."""
from datetime import timedelta

import pytest

from app.application.models import FundingUnavailableError, PhotoCleanupOptions
from app.application.services import PhotoCleanupService
from app.domain.cleanup import FundingExistence, PhotoKeyStatus, PhotoKeyStatusResult
from app.domain.photo import PhotoPurpose
from tests.fakes import (
    FUNDING_ID,
    NOW,
    FakeCards,
    FakeCdn,
    FakeClock,
    FakeFunding,
    FakePhotos,
    FakeStorage,
    FakeUnitOfWork,
    make_card,
    make_photo,
)

OPTIONS = PhotoCleanupOptions(batch_size=2, unlinked_grace_hours=24)
OLD = NOW - timedelta(hours=30)


def key(letter):
    return letter * 22 + "AA"


class Env:
    def __init__(self, photos=(), cards=(), result=None, funding_error=None, storage=None, cdn=None):
        self.photos, self.cards = FakePhotos(list(photos)), FakeCards(list(cards))
        self.funding = FakeFunding(error=funding_error, status_result=result)
        self.storage, self.cdn, self.uow = storage or FakeStorage(), cdn or FakeCdn(), FakeUnitOfWork()
        self.service = PhotoCleanupService(self.photos, self.cards, self.funding, self.storage, self.cdn, self.uow,
                                           FakeClock())

    def run(self):
        return self.service.cleanup_photos(OPTIONS)


def test_nothing_to_do_skips_funding_call_and_commits():
    env = Env()
    response = env.run()
    assert (response.deleted_cards, response.deleted_photos, response.failed, response.skipped) == (0, 0, 0, False)
    assert env.funding.calls == [] and env.uow.events == ["begin", "commit"]


def test_funding_failure_deletes_nothing_and_reports_skipped():
    env = Env([make_photo(key("a"), PhotoPurpose.GIFT, uploaded_at=OLD)], funding_error=FundingUnavailableError("t"))
    response = env.run()
    assert response.skipped is True and env.storage.calls == [] and env.cdn.calls == []
    assert key("a") in env.photos.items


def test_deletes_cards_and_unreferenced_photos_in_batches_and_invalidates_cdn_once():
    gift = [make_photo(key(c), PhotoPurpose.GIFT, uploaded_at=OLD) for c in "abc"]  # 3장 -> 묶음 2건씩 2번
    used = make_photo(key("d"), PhotoPurpose.GIFT, uploaded_at=OLD)
    result = PhotoKeyStatusResult(
        items=[PhotoKeyStatus(p.photo_key, False) for p in gift] + [PhotoKeyStatus(used.photo_key, True)],
        fundings=[FundingExistence(FUNDING_ID, False)])
    env = Env([*gift, used], [make_card()], result)
    response = env.run()
    assert (response.deleted_cards, response.deleted_photos, response.failed, response.skipped) == (1, 3, 0, False)
    assert set(env.photos.items) == {used.photo_key} and env.cards.items == {}
    assert len(env.cdn.calls) == 1 and len(env.cdn.calls[0]) == 3
    assert env.funding.calls[0][1] == sorted(key(c) for c in "abcd")  # 묶음을 모두 읽은 뒤 한 번에 확인


def test_object_delete_failure_keeps_metadata_for_retry_and_counts_failed():
    good, bad = make_photo(key("a"), PhotoPurpose.GIFT, uploaded_at=OLD), make_photo(key("b"), PhotoPurpose.GIFT,
                                                                                       uploaded_at=OLD)
    result = PhotoKeyStatusResult(items=[PhotoKeyStatus(good.photo_key, False), PhotoKeyStatus(bad.photo_key, False)])
    env = Env([good, bad], result=result, storage=FakeStorage(delete_failures={bad.storage_path}))
    response = env.run()
    assert (response.deleted_photos, response.failed) == (1, 1)
    assert set(env.photos.items) == {bad.photo_key} and env.cdn.calls == [[good.storage_path]]


def test_cdn_failure_does_not_fail_the_job():
    photo = make_photo(key("a"), PhotoPurpose.GIFT, uploaded_at=OLD)
    env = Env([photo], result=PhotoKeyStatusResult(items=[PhotoKeyStatus(photo.photo_key, False)]),
              cdn=FakeCdn(result=False))
    assert env.run().deleted_photos == 1


def test_no_deleted_photo_means_no_cdn_call():
    photo = make_photo(key("a"), PhotoPurpose.GIFT, uploaded_at=OLD)
    env = Env([photo], result=PhotoKeyStatusResult(items=[PhotoKeyStatus(photo.photo_key, True)]))
    env.run()
    assert env.cdn.calls == []


def test_unexpected_error_rolls_back_whole_run():
    env = Env([make_photo(key("a"), PhotoPurpose.GIFT, uploaded_at=OLD)])
    env.photos.lock_active_batch = lambda after, limit: (_ for _ in ()).throw(RuntimeError("db"))  # type: ignore
    with pytest.raises(RuntimeError):
        env.run()
    assert env.uow.events == ["begin", "rollback"]


def test_card_keyset_paging_reads_past_one_batch():
    cards = [make_card(funding_id=f"00000000-0000-4000-8000-00000000000{i}", invite_token=key(str(i)))
             for i in range(5)]
    env = Env(cards=cards, result=PhotoKeyStatusResult(fundings=[FundingExistence(c.funding_id, False) for c in cards]))
    assert env.run().deleted_cards == 5
