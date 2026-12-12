"""도메인 규칙 테스트: 사진·카드·미리보기·정리 대상 선별."""
from datetime import timedelta

import pytest

from app.domain import cleanup_rules, closing_card_rules, photo_rules, preview_rules
from app.domain.cleanup import FundingExistence, PhotoKeyStatus, PhotoKeyStatusResult
from app.domain.closing_card import CardSaveDecision
from app.domain.photo import PhotoPurpose, ProcessedImage
from tests.fakes import FUNDING_ID, INVITE_TOKEN, MEMBER_ID, NOW, OTHER_MEMBER_ID, PHOTO_KEY, make_photo, make_summary


def test_photo_key_is_unpredictable_url_safe_and_valid():
    keys = {photo_rules.new_photo_key() for _ in range(50)}
    assert len(keys) == 50
    assert all(photo_rules.is_valid_photo_key(k) and len(k) >= 22 for k in keys)


@pytest.mark.parametrize("key", ["", "short", "a" * 65, "k7Qm2xLp9RtV4bNc8sW!1a", "../../etc/passwd/aaaaaaaa"])
def test_invalid_photo_keys_are_rejected(key):
    assert not photo_rules.is_valid_photo_key(key)


def test_storage_path_and_new_photo():
    assert photo_rules.storage_path_for(PHOTO_KEY) == f"photos/{PHOTO_KEY}.jpg"
    photo = photo_rules.new_photo(MEMBER_ID, PhotoPurpose.GIFT, ProcessedImage(b"x", 10, 20, 1), NOW)
    assert (photo.owner_member_id, photo.width, photo.height, photo.funding_id) == (MEMBER_ID, 10, 20, None)
    assert photo.storage_path == f"photos/{photo.photo_key}.jpg"


def test_photo_usable_for_card_requires_owner_and_purchase():
    assert photo_rules.is_usable_for_card(make_photo(), MEMBER_ID)
    assert not photo_rules.is_usable_for_card(None, MEMBER_ID)
    assert not photo_rules.is_usable_for_card(make_photo(owner=OTHER_MEMBER_ID), MEMBER_ID)
    assert not photo_rules.is_usable_for_card(make_photo(purpose=PhotoPurpose.GIFT), MEMBER_ID)


def test_decide_can_save_checks_owner_first_then_status():
    assert closing_card_rules.decide_can_save(MEMBER_ID, make_summary()) is CardSaveDecision.ALLOWED
    assert closing_card_rules.decide_can_save(MEMBER_ID, make_summary(status="CLOSED_DEADLINE")) \
        is CardSaveDecision.ALLOWED
    assert closing_card_rules.decide_can_save(OTHER_MEMBER_ID, make_summary(status="OPEN")) \
        is CardSaveDecision.NOT_OWNER  # 주인공 확인이 먼저
    assert closing_card_rules.decide_can_save(MEMBER_ID, make_summary(status="OPEN")) is CardSaveDecision.NOT_CLOSED
    assert closing_card_rules.decide_can_save(
        MEMBER_ID, make_summary(owner_member_id=None, status="PAUSED")) is CardSaveDecision.NOT_OWNER


def test_build_card_hashes_token_and_sets_extra_line_only_for_switch_gift():
    plain = closing_card_rules.build_card(MEMBER_ID, make_summary(), "THX-01", None, NOW)
    switched = closing_card_rules.build_card(MEMBER_ID, make_summary(applied_rule="SWITCH_GIFT"), "THX-01", None, NOW)
    assert plain.invite_token_hash == closing_card_rules.hash_invite_token(INVITE_TOKEN)
    assert INVITE_TOKEN not in plain.invite_token_hash and len(plain.invite_token_hash) == 64
    assert closing_card_rules.extra_line(plain) is None
    assert closing_card_rules.extra_line(switched) == closing_card_rules.EXTRA_LINE_SWITCH_GIFT


def test_build_card_without_invite_token_is_an_error():
    with pytest.raises(ValueError):
        closing_card_rules.build_card(MEMBER_ID, make_summary(invite_token=None), "THX-01", None, NOW)


def test_invite_token_format():
    assert closing_card_rules.is_valid_invite_token(INVITE_TOKEN)
    assert not closing_card_rules.is_valid_invite_token("짧음")
    assert not closing_card_rules.is_valid_invite_token("<script>" + "a" * 20)


FALLBACK = preview_rules.default_meta("wishmoa", "설명", "http://cdn/default.png")


def test_preview_meta_uses_gift_name_and_photo_for_open_and_closed():
    for status in ("OPEN", "CLOSED_GOAL", "CLOSED_DEADLINE"):
        meta = preview_rules.decide_meta(make_summary(status=status), "설명", "http://cdn/p.jpg", FALLBACK)
        assert (meta.title, meta.image_url) == ("무선 이어폰", "http://cdn/p.jpg")


def test_preview_meta_falls_back_without_photo_or_for_paused_missing_or_blank_name():
    assert preview_rules.decide_meta(make_summary(), "설명", None, FALLBACK).image_url == FALLBACK.image_url
    assert preview_rules.decide_meta(make_summary(status="PAUSED"), "설명", "x", FALLBACK) is FALLBACK
    assert preview_rules.decide_meta(None, "설명", "x", FALLBACK) is FALLBACK
    assert preview_rules.decide_meta(make_summary(gift_name="  "), "설명", "x", FALLBACK) is FALLBACK


def result(items=(), fundings=()):
    return PhotoKeyStatusResult(items=list(items), fundings=list(fundings))


def old(hours=25):
    return NOW - timedelta(hours=hours)


def test_gift_photo_deleted_only_when_unreferenced_and_grace_passed():
    gift = make_photo("g" * 22 + "AA", PhotoPurpose.GIFT, uploaded_at=old())
    fresh = make_photo("f" * 22 + "AA", PhotoPurpose.GIFT, uploaded_at=old(1))
    used = make_photo("u" * 22 + "AA", PhotoPurpose.GIFT, uploaded_at=old())
    unknown = make_photo("n" * 22 + "AA", PhotoPurpose.GIFT, uploaded_at=old())
    statuses = result([PhotoKeyStatus(gift.photo_key, False), PhotoKeyStatus(fresh.photo_key, False),
                       PhotoKeyStatus(used.photo_key, True)])
    plan = cleanup_rules.select_targets([gift, fresh, used, unknown], [], statuses, NOW, 24)
    assert [p.photo_key for p in plan.photos] == [gift.photo_key]  # 결과에 없는 키(unknown)는 남김


def test_purchase_photo_deleted_when_unlinked_after_grace_or_card_deleted():
    unlinked = make_photo("a" * 22 + "AA", uploaded_at=old())
    unlinked_fresh = make_photo("b" * 22 + "AA", uploaded_at=old(2))
    linked = make_photo("c" * 22 + "AA", uploaded_at=old(), funding_id=FUNDING_ID)
    linked_gone = make_photo("d" * 22 + "AA", uploaded_at=old(2), funding_id="gone-id")
    plan = cleanup_rules.select_targets([unlinked, unlinked_fresh, linked, linked_gone], [FUNDING_ID, "gone-id"],
                                        result(fundings=[FundingExistence(FUNDING_ID, True),
                                                         FundingExistence("gone-id", False)]), NOW, 24)
    assert plan.card_funding_ids == ["gone-id"]
    assert {p.photo_key for p in plan.photos} == {unlinked.photo_key, linked_gone.photo_key}


def test_cards_kept_when_missing_from_result():
    plan = cleanup_rules.select_targets([], [FUNDING_ID], result(), NOW, 24)
    assert plan.card_funding_ids == []
