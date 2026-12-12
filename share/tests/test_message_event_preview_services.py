"""문구·공유 기록·미리보기 서비스 테스트."""
import pytest

from app.application.models import (
    FundingUnavailableError,
    ShareChannel,
    ShareError,
    ShareEventRequest,
    ShareType,
)
from app.application.services import MessageService, PreviewService, ShareEventService
from tests.fakes import (
    CDN,
    FUNDING_ID,
    INVITE_TOKEN,
    NOW,
    PHOTO_KEY,
    FakeActivityLog,
    FakeClock,
    FakeContent,
    FakeFunding,
    FakeStorage,
    make_summary,
)


def test_invite_messages_carry_fixed_line():
    response = MessageService(FakeContent()).list_invite_messages("BIRTHDAY")
    assert response.occasion == "BIRTHDAY" and response.messages[0].fixed_line


def test_closing_card_phrases_listed():
    phrases = MessageService(FakeContent()).list_closing_card_phrases().phrases
    assert [p.phrase_id for p in phrases] == ["THX-01", "THX-02"]


def test_message_settings_error_propagates():
    with pytest.raises(RuntimeError):
        MessageService(FakeContent(error=RuntimeError("설정 없음"))).list_invite_messages("BIRTHDAY")


def event(share_type="INVITE", channel="KAKAO"):
    return ShareEventRequest(funding_id=FUNDING_ID, share_type=share_type, channel=channel)


def test_record_share_event_appends_without_personal_fields():
    log = FakeActivityLog()
    ShareEventService(log, FakeClock()).record_share_event(event("INVITE_DELEGATE", "LINK_COPY"))
    entry = log.entries[0]
    assert (entry.event_name, entry.funding_id, entry.step, entry.choice, entry.amount, entry.occurred_at) == (
        "share_sent", FUNDING_ID, "INVITE_DELEGATE", "LINK_COPY", None, NOW)
    assert not hasattr(entry, "member_id")


def test_all_documented_share_values_are_accepted():
    log = FakeActivityLog()
    service = ShareEventService(log, FakeClock())
    for share_type in ShareType:
        for channel in ShareChannel:
            service.record_share_event(event(share_type.value, channel.value))
    assert len(log.entries) == 12


@pytest.mark.parametrize("share_type,channel", [("BOGUS", "KAKAO"), ("INVITE", "FAX"), ("invite", "KAKAO")])
def test_unknown_share_values_are_rejected_without_logging(share_type, channel):
    log = FakeActivityLog()
    with pytest.raises(ShareError) as caught:
        ShareEventService(log, FakeClock()).record_share_event(event(share_type, channel))
    assert (caught.value.code, caught.value.status_code) == ("INVALID_SHARE_EVENT", 422) and not log.entries


def make_preview(funding):
    return PreviewService(funding, FakeContent(), FakeStorage())


def test_bad_token_format_returns_default_card_without_calling_funding():
    funding = FakeFunding(make_summary())
    meta = make_preview(funding).build_preview("<bad>")
    assert meta.title == "wishmoa" and meta.image_url == f"{CDN}/defaults/og.png" and funding.calls == []


def test_open_funding_uses_gift_name_and_photo_cdn_url():
    meta = make_preview(FakeFunding(make_summary(status="OPEN"))).build_preview(INVITE_TOKEN)
    assert (meta.title, meta.image_url) == ("무선 이어폰", f"{CDN}/photos/{PHOTO_KEY}.jpg")


def test_invalid_photo_key_from_funding_uses_default_image():
    meta = make_preview(FakeFunding(make_summary(photo_key="../x"))).build_preview(INVITE_TOKEN)
    assert meta.title == "무선 이어폰" and meta.image_url == f"{CDN}/defaults/og.png"


@pytest.mark.parametrize("funding", [
    FakeFunding(None), FakeFunding(error=FundingUnavailableError("timeout")),
    FakeFunding(make_summary(status="PAUSED")),
])
def test_missing_failed_or_paused_returns_default_card(funding):
    assert make_preview(funding).build_preview(INVITE_TOKEN).title == "wishmoa"
