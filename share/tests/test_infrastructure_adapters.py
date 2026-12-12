"""어댑터 테스트: 문구 설정, funding 호출, S3, CloudFront."""
import json

import httpx
import pytest
from botocore.exceptions import ClientError

from app.application.models import FundingUnavailableError, StorageError
from app.infrastructure.cloudfront_invalidator import CloudFrontInvalidator, RecordingCdnInvalidator
from app.infrastructure.content_document import parse_content
from app.infrastructure.content_settings import FileContentSettings, ParameterStoreContentSettings
from app.infrastructure.http_funding_client import HttpFundingClient
from app.infrastructure.internal_http import InternalHttpClient
from app.infrastructure.s3_photo_storage import S3PhotoStorage
from tests.fakes import FUNDING_ID, INVITE_TOKEN, NOW, PHOTO_KEY, FakeClock

CONTENT_PATH = "config/content.json"
CDN = "http://cdn.test/bucket"


def test_real_content_file_gives_preset_messages_with_fixed_line():
    settings = FileContentSettings(CONTENT_PATH, CDN)
    messages = settings.invite_messages("BIRTHDAY")
    kinds = [m.kind for m in messages]
    assert 2 <= kinds.count("INVITE") <= 3 and kinds.count("INVITE_DELEGATE") == 1
    assert all(m.fixed_line == "못 보태도 괜찮아, 마음만으로도 고마워" for m in messages)
    assert [p.phrase_id for p in settings.closing_card_phrases()][:1] == ["THX-01"]
    assert settings.invite_messages("WEDDING") == []
    assert settings.preview_defaults().default_image_url == f"{CDN}/defaults/og-default.png"
    assert settings.survey_url() == ""  # 결정 ③: 임시 주소(forms.example.com)는 실제 주소가 생기기 전까지 비움


def test_file_settings_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        FileContentSettings("config/none.json", CDN).survey_url()


def test_parse_content_keeps_empty_survey_url():
    """surveyUrl ""은 형식 오류가 아니며 그대로 빈 값으로 둠."""
    with open(CONTENT_PATH, encoding="utf-8") as stream:
        document = json.load(stream)
    assert parse_content({**document, "surveyUrl": ""}, CDN).survey_url == ""


def test_parse_content_rejects_malformed_document():
    with pytest.raises(ValueError):
        parse_content({"fixedLine": "x"}, CDN)


class FakeSsm:
    def __init__(self, document):
        self.document, self.calls = document, []

    def get_parameter(self, Name):  # noqa: N803 (boto3 인자 이름)
        self.calls.append(Name)
        return {"Parameter": {"Value": json.dumps(self.document)}}


class MovingClock:
    def __init__(self):
        self.current = NOW

    def now(self):
        return self.current


def test_parameter_store_settings_cache_until_expiry():
    with open(CONTENT_PATH, encoding="utf-8") as stream:
        document = json.load(stream)
    ssm, clock = FakeSsm(document), MovingClock()
    settings = ParameterStoreContentSettings("/wishmoa/share/", CDN, 60, clock, lambda: ssm)
    settings.survey_url()
    settings.closing_card_phrases()
    assert ssm.calls == ["/wishmoa/share/content"]
    from datetime import timedelta
    clock.current = NOW + timedelta(seconds=61)
    settings.survey_url()
    assert len(ssm.calls) == 2
    assert FakeClock().now() == NOW


def make_funding(handler, retry=1):
    shared = httpx.Client(transport=httpx.MockTransport(handler))
    return HttpFundingClient(InternalHttpClient("http://funding.test", "tok", 2.0, retry, lambda: shared))


SUMMARY_BODY = {"fundingId": FUNDING_ID, "ownerMemberId": "m-1", "inviteToken": INVITE_TOKEN, "giftName": "이어폰",
                "photoKey": PHOTO_KEY, "status": "CLOSED_GOAL", "appliedRule": "SWITCH_GIFT"}


def test_public_summary_by_id_and_token_map_fields_and_send_token():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=SUMMARY_BODY)

    client = make_funding(handler)
    summary = client.get_public_summary_by_funding_id(FUNDING_ID)
    client.get_public_summary_by_invite_token(INVITE_TOKEN)
    assert (summary.owner_member_id, summary.applied_rule, summary.status) == ("m-1", "SWITCH_GIFT", "CLOSED_GOAL")
    assert seen[0].url.path == f"/internal/v1/fundings/{FUNDING_ID}/public-summary"
    assert seen[1].url.path == f"/internal/v1/fundings/invitations/{INVITE_TOKEN}/public-summary"
    assert seen[0].headers["X-Internal-Token"] == "tok"


def test_public_summary_404_is_none_and_server_errors_are_unavailable():
    assert make_funding(lambda r: httpx.Response(404)).get_public_summary_by_funding_id(FUNDING_ID) is None
    calls = []

    def always_503(request):
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(FundingUnavailableError):
        make_funding(always_503).get_public_summary_by_invite_token(INVITE_TOKEN)
    assert len(calls) == 2  # 첫 시도 + 재시도 1회
    with pytest.raises(FundingUnavailableError):
        make_funding(lambda r: httpx.Response(200, json={"status": "OPEN"})).get_public_summary_by_funding_id("x")


def test_summary_path_encodes_untrusted_segments():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(404)

    make_funding(handler).get_public_summary_by_invite_token("a/../b?x=1")
    assert "/../" not in seen[0] and "?x=1" not in seen[0]


def test_photo_key_status_chunks_by_500_and_merges():
    bodies = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        return httpx.Response(200, json={
            "items": [{"photoKey": k, "referenced": False} for k in body["photoKeys"]],
            "fundings": [{"fundingId": f, "exists": False} for f in body["fundingIds"]]})

    keys = [f"{i:022d}" for i in range(1200)]
    result = make_funding(handler).get_photo_key_status(keys, ["f-1"])
    assert [len(b["photoKeys"]) for b in bodies] == [500, 500, 200]
    assert len(result.items) == 1200 and [f.funding_id for f in result.fundings] == ["f-1"]


def test_photo_key_status_empty_input_makes_no_call_and_failure_is_unavailable():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(500)

    client = make_funding(handler)
    assert client.get_photo_key_status([], []).items == [] and calls == []
    with pytest.raises(FundingUnavailableError):
        client.get_photo_key_status(["k" * 22], [])


class FakeS3:
    def __init__(self, error=None):
        self.error, self.calls = error, []

    def put_object(self, **kwargs):
        self.calls.append(("put", kwargs))
        if self.error:
            raise self.error

    def delete_object(self, **kwargs):
        self.calls.append(("delete", kwargs))
        if self.error:
            raise self.error


def client_error():
    return ClientError({"Error": {"Code": "500", "Message": "SECRET-DETAIL"}}, "PutObject")


def test_s3_put_delete_and_public_url():
    s3 = FakeS3()
    storage = S3PhotoStorage("bucket", CDN + "/", 2.0, lambda: s3)
    storage.put("photos/a.jpg", b"x", "image/jpeg")
    storage.delete("photos/a.jpg")
    assert s3.calls[0][1]["Bucket"] == "bucket" and s3.calls[0][1]["ContentType"] == "image/jpeg"
    assert s3.calls[1][1] == {"Bucket": "bucket", "Key": "photos/a.jpg"}
    assert storage.public_url("photos/a.jpg") == f"{CDN}/photos/a.jpg"


def test_s3_failures_become_storage_error_without_leaking_details():
    storage = S3PhotoStorage("bucket", CDN, 2.0, lambda: FakeS3(client_error()))
    for call in (lambda: storage.put("p", b"x", "image/jpeg"), lambda: storage.delete("p")):
        with pytest.raises(StorageError) as caught:
            call()
        assert "SECRET-DETAIL" not in caught.value.reason


class FakeCloudFront:
    def __init__(self, error=None):
        self.error, self.calls = error, []

    def create_invalidation(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error


def test_cloudfront_invalidation_single_request_and_failure_is_false():
    fake = FakeCloudFront()
    assert CloudFrontInvalidator("DIST", 2.0, 1, lambda: fake).invalidate(["photos/a.jpg", "photos/b.jpg"]) is True
    batch = fake.calls[0]["InvalidationBatch"]
    assert (fake.calls[0]["DistributionId"], batch["Paths"]["Items"], batch["Paths"]["Quantity"]) == (
        "DIST", ["/photos/a.jpg", "/photos/b.jpg"], 2)
    assert CloudFrontInvalidator("DIST", 2.0, 1, lambda: FakeCloudFront(client_error())).invalidate(["p"]) is False
    assert RecordingCdnInvalidator().invalidate(["p"]) is True
