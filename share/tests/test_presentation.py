"""표현 계층 테스트. 실제 서비스를 가짜 포트 위에 조립한 컨테이너로 8개 API를 호출함."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.application.models import (
    ApiConfig,
    FundingUnavailableError,
    PhotoCleanupOptions,
    PhotoUploadLimits,
    ShareError,
)
from app.application.services import (
    ClosingCardService,
    MessageService,
    PhotoCleanupService,
    PhotoService,
    PreviewService,
    ShareEventService,
)
from app.container import ShareContainer
from app.presentation.api import create_app
from app.presentation.security import InternalTokenGuard
from tests.fakes import (
    FUNDING_ID,
    INVITE_TOKEN,
    MEMBER_ID,
    PHOTO_KEY,
    SURVEY_URL,
    FakeActivityLog,
    FakeCards,
    FakeCdn,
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

INTERNAL = "test-internal-token"
AUTH = {"X-Member-Id": MEMBER_ID}


def build(funding=None, photos=None, cards=None, processor=None, max_bytes=2048, content=None):
    funding = funding or FakeFunding(make_summary())
    photos = photos or FakePhotos([make_photo()])
    cards = cards or FakeCards()
    content = content or FakeContent()
    storage, log, uow, clock = FakeStorage(), FakeActivityLog(), FakeUnitOfWork(), FakeClock()
    container = ShareContainer(
        message_service=MessageService(content), share_event_service=ShareEventService(log, clock),
        preview_service=PreviewService(funding, content, storage),
        photo_service=PhotoService(processor or FakeProcessor(), storage, photos, clock),
        closing_card_service=ClosingCardService(content, funding, photos, cards, storage, log, uow, clock),
        photo_cleanup_service=PhotoCleanupService(photos, cards, funding, storage, FakeCdn(), uow, clock),
        internal_guard=InternalTokenGuard(INTERNAL, "INTERNAL_TOKEN_INVALID"),
        cleanup_options=PhotoCleanupOptions(10, 24),
        upload_limits=PhotoUploadLimits(max_bytes, frozenset({"image/jpeg", "image/png", "image/heic", "image/webp"})))
    return TestClient(create_app(container, ApiConfig())), log, cards


def client(**kwargs):
    return build(**kwargs)[0]


def test_health():
    assert client().get("/health").json() == {"status": "UP"}


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/share/invite-messages"), ("get", "/api/v1/share/closing-card-phrases"),
    ("post", "/api/v1/share/events"), ("post", "/api/v1/share/photos"),
    ("put", f"/api/v1/share/fundings/{FUNDING_ID}/closing-card"),
])
def test_member_paths_require_member_header(method, path):
    response = getattr(client(), method)(path)
    assert response.status_code == 401 and response.json()["code"] == "UNAUTHORIZED"
    assert response.headers["cache-control"] == "no-store"


def test_malformed_member_header_is_unauthorized():
    assert client().get("/api/v1/share/invite-messages", headers={"X-Member-Id": "not-a-uuid"}).status_code == 401


def test_list_invite_messages_uses_camel_case_and_validates_occasion():
    http = client()
    body = http.get("/api/v1/share/invite-messages", headers=AUTH).json()
    assert body["occasion"] == "BIRTHDAY" and body["messages"][0]["messageId"] == "INV-1"
    assert body["messages"][0]["fixedLine"]
    bad = http.get("/api/v1/share/invite-messages?occasion=WEDDING", headers=AUTH)
    assert bad.status_code == 422 and bad.json()["code"] == "VALIDATION_FAILED"


def test_list_closing_card_phrases():
    body = client().get("/api/v1/share/closing-card-phrases", headers=AUTH).json()
    assert body["phrases"][0] == {"phraseId": "THX-01", "text": "고마워"}


def test_share_event_accepts_with_202_and_empty_body():
    http, log, _ = build()
    response = http.post("/api/v1/share/events", headers=AUTH,
                         json={"fundingId": FUNDING_ID, "shareType": "INVITE", "channel": "KAKAO"})
    assert response.status_code == 202 and response.content == b"" and len(log.entries) == 1


def test_share_event_validation_and_invalid_values():
    http = client()
    missing = http.post("/api/v1/share/events", headers=AUTH, json={"shareType": "INVITE"})
    assert missing.status_code == 422 and missing.json()["code"] == "VALIDATION_FAILED"
    bad_id = http.post("/api/v1/share/events", headers=AUTH,
                       json={"fundingId": "nope", "shareType": "INVITE", "channel": "KAKAO"})
    assert bad_id.json()["code"] == "VALIDATION_FAILED" and "nope" not in bad_id.text  # 입력값을 되울리지 않음
    invalid = http.post("/api/v1/share/events", headers=AUTH,
                        json={"fundingId": FUNDING_ID, "shareType": "X", "channel": "KAKAO"})
    assert invalid.status_code == 422 and invalid.json()["code"] == "INVALID_SHARE_EVENT"


def test_preview_returns_og_html_without_login_and_escapes_gift_name():
    http = client(funding=FakeFunding(make_summary(gift_name='<script>alert("x")</script> & "이어폰"')))
    response = http.get(f"/api/v1/share/previews/{INVITE_TOKEN}")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert response.headers["x-robots-tag"] == "noindex, nofollow" and response.headers["cache-control"] == "no-store"
    assert "<script>" not in response.text and "&lt;script&gt;" in response.text
    assert 'og:title' in response.text and f"photos/{PHOTO_KEY}.jpg" in response.text


@pytest.mark.parametrize("funding", [FakeFunding(None), FakeFunding(error=FundingUnavailableError("t")),
                                     FakeFunding(make_summary(status="PAUSED"))])
def test_preview_failures_still_return_200_default_card(funding):
    response = client(funding=funding).get(f"/api/v1/share/previews/{INVITE_TOKEN}")
    assert response.status_code == 200 and 'content="wishmoa"' in response.text


def test_preview_bad_token_is_default_card_not_error():
    response = client().get("/api/v1/share/previews/%3Cbad%3E")
    assert response.status_code == 200 and 'content="wishmoa"' in response.text
    assert "금액" not in response.text and "계좌" not in response.text


def jpeg_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, format="JPEG")
    return buffer.getvalue()


def upload(http, content=None, content_type="image/jpeg", purpose="GIFT", headers=AUTH, name="a.jpg"):
    return http.post("/api/v1/share/photos", headers=headers, data={"purpose": purpose} if purpose else {},
                     files={"file": (name, content if content is not None else jpeg_bytes(), content_type)})


def test_upload_returns_201_with_photo_key_and_url():
    response = upload(client())
    body = response.json()
    assert response.status_code == 201 and set(body) == {"photoKey", "url", "width", "height"}
    assert body["url"].endswith(f"photos/{body['photoKey']}.jpg")


def test_upload_rejects_bad_purpose_and_missing_file_with_422():
    http = client()
    assert upload(http, purpose="OTHER").json()["code"] == "INVALID_PHOTO_REQUEST"
    missing_purpose = upload(http, purpose=None)
    assert missing_purpose.status_code == 422 and missing_purpose.json()["code"] == "VALIDATION_FAILED"
    no_file = http.post("/api/v1/share/photos", headers=AUTH, data={"purpose": "GIFT"})
    assert no_file.status_code == 422


def test_upload_unsupported_declared_type_and_non_multipart_are_415():
    http = client()
    response = upload(http, content_type="application/pdf")
    assert (response.status_code, response.json()["code"]) == (415, "UNSUPPORTED_MEDIA_TYPE")
    json_body = http.post("/api/v1/share/photos", headers=AUTH, json={"purpose": "GIFT"})
    assert json_body.status_code in (415, 422)


def test_upload_over_limit_is_413():
    http = client(max_bytes=100)
    response = upload(http, content=b"x" * 500)
    assert (response.status_code, response.json()["code"]) == (413, "PHOTO_TOO_LARGE")


def test_upload_processing_failure_is_422_unsupported_photo():
    processor = FakeProcessor(ShareError("UNSUPPORTED_PHOTO", "다른 사진으로 올려 주세요", 422))
    response = upload(client(processor=processor))
    assert (response.status_code, response.json()["code"]) == (422, "UNSUPPORTED_PHOTO")


def save(http, body=None, funding_id=FUNDING_ID, headers=AUTH):
    return http.put(f"/api/v1/share/fundings/{funding_id}/closing-card", headers=headers,
                    json=body if body is not None else {"phraseId": "THX-01"})


def test_save_closing_card_returns_camel_case_card_without_money_fields():
    http, _, cards = build()
    response = save(http, {"phraseId": "THX-01", "photoKey": PHOTO_KEY})
    body = response.json()
    assert response.status_code == 200 and body["phrase"] == "고마워" and body["surveyUrl"] == SURVEY_URL
    assert body["photoUrl"].endswith(f"photos/{PHOTO_KEY}.jpg") and FUNDING_ID in cards.items
    assert not {"amount", "account", "friendName", "name"} & set(body)


def test_save_closing_card_error_mapping():
    assert save(client(), {"phraseId": "NOPE"}).json()["code"] == "INVALID_PHRASE"
    assert save(client(), {}).json()["code"] == "VALIDATION_FAILED"
    assert save(client(), {"phraseId": "THX-01", "photoKey": "short"}).json()["code"] == "VALIDATION_FAILED"
    assert save(client(), funding_id="not-a-uuid").json()["code"] == "VALIDATION_FAILED"
    assert save(client(funding=FakeFunding(None))).status_code == 404
    assert save(client(funding=FakeFunding(error=FundingUnavailableError("t")))).status_code == 503
    assert save(client(funding=FakeFunding(make_summary(owner_member_id="other")))).status_code == 403
    assert save(client(funding=FakeFunding(make_summary(status="OPEN")))).status_code == 409
    assert save(client(), {"phraseId": "THX-01", "photoKey": "z" * 24}).json()["code"] == "INVALID_PHOTO_KEY"


def test_closing_card_with_empty_survey_url_is_sent_as_empty_string():
    """결정 ③: 실제 설문 주소가 생기기 전에는 surveyUrl을 ""로 내보내고(200), 화면은 설문 안내를 숨김."""
    cards = FakeCards([make_card(photo_key=PHOTO_KEY)])
    http, _, _ = build(cards=cards, content=FakeContent(survey_url=""))
    saved = save(http, {"phraseId": "THX-01"})
    assert saved.status_code == 200 and saved.json()["surveyUrl"] == ""
    found = http.get(f"/api/v1/share/invitations/{INVITE_TOKEN}/closing-card")
    assert found.status_code == 200 and found.json()["surveyUrl"] == ""


def test_get_closing_card_by_invitation_found_headers_and_not_found():
    http = client(cards=FakeCards([make_card(photo_key=PHOTO_KEY)]))
    found = http.get(f"/api/v1/share/invitations/{INVITE_TOKEN}/closing-card")
    assert found.status_code == 200 and found.json()["surveyUrl"] == SURVEY_URL
    assert found.headers["x-robots-tag"] == "noindex" and found.headers["cache-control"] == "no-store"
    for token in ("z" * 22, "short", "%3Cbad%3E"):
        missing = http.get(f"/api/v1/share/invitations/{token}/closing-card")
        assert (missing.status_code, missing.json()["code"]) == (404, "CLOSING_CARD_NOT_FOUND")


def test_cleanup_job_requires_internal_token_and_returns_result():
    http = client()
    for headers in ({}, {"X-Internal-Token": "wrong"}):
        response = http.post("/internal/v1/share/jobs/photo-cleanup", headers=headers)
        assert (response.status_code, response.json()["code"]) == (401, "INTERNAL_TOKEN_INVALID")
    ok = http.post("/internal/v1/share/jobs/photo-cleanup", headers={"X-Internal-Token": INTERNAL})
    assert ok.status_code == 200 and set(ok.json()) == {"deletedCards", "deletedPhotos", "failed", "skipped"}


def test_empty_expected_internal_token_rejects_everything():
    guard = InternalTokenGuard("", "INTERNAL_TOKEN_INVALID")
    for given in ("", None):
        with pytest.raises(ShareError):
            guard.verify(given)
