"""InternalHttpClient · HttpFundingClient 테스트. httpx MockTransport로 funding 응답을 흉내 냄."""
import httpx
import pytest

from app.application.models import FundingUnavailableError
from app.infrastructure.http_funding_client import HttpFundingClient
from app.infrastructure.internal_http import InternalCallError, InternalHttpClient

TOKEN = "test-internal-token"


def make_http(handler, retry_count=1):
    shared = httpx.Client(transport=httpx.MockTransport(handler))
    return InternalHttpClient("http://funding.test/", TOKEN, 2.0, retry_count, lambda: shared)


def test_sends_internal_token_header_and_query():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"nextRoute": "FUNDING_HOME", "fundingId": "f-1", "status": "OPEN"})

    summary = HttpFundingClient(make_http(handler)).find_active_funding("m-1")
    assert (summary.funding_id, summary.status, summary.funding_route) == ("f-1", "OPEN", "FUNDING_HOME")
    assert seen[0].headers["X-Internal-Token"] == TOKEN
    assert seen[0].url.path == "/internal/v1/fundings/active" and seen[0].url.params["memberId"] == "m-1"


def test_retries_once_on_5xx_then_succeeds():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503) if len(calls) == 1 else httpx.Response(200, json={"nextRoute": "GIFT_CREATE"})

    assert HttpFundingClient(make_http(handler)).find_active_funding("m-1").funding_route == "GIFT_CREATE"
    assert len(calls) == 2


def test_retries_on_timeout_and_fails_after_retry_budget():
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ReadTimeout("느림")

    with pytest.raises(FundingUnavailableError):
        HttpFundingClient(make_http(handler)).find_active_funding("m-1")
    assert len(calls) == 2  # 첫 시도 + 재시도 1회


def test_does_not_retry_4xx():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(401, json={"code": "INTERNAL_TOKEN_INVALID"})

    with pytest.raises(FundingUnavailableError):
        HttpFundingClient(make_http(handler)).find_active_funding("m-1")
    assert len(calls) == 1


def test_persistent_5xx_is_unavailable_for_both_calls():
    client = HttpFundingClient(make_http(lambda request: httpx.Response(500)))
    with pytest.raises(FundingUnavailableError):
        client.find_active_funding("m-1")
    with pytest.raises(FundingUnavailableError):
        client.delete_member_fundings("m-1")


def test_invalid_body_is_treated_as_unavailable():
    client = HttpFundingClient(make_http(lambda request: httpx.Response(200, json={"unexpected": 1})))
    with pytest.raises(FundingUnavailableError):
        client.find_active_funding("m-1")


def test_delete_member_fundings_posts_member_id_and_returns_count():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"deletedFundingIds": ["f-1"], "deletedCount": 1})

    assert HttpFundingClient(make_http(handler)).delete_member_fundings("m-1") == 1
    assert seen[0].method == "POST" and seen[0].url.path == "/internal/v1/fundings/member-deletions"
    assert seen[0].read() == b'{"memberId":"m-1"}'


def test_internal_http_raises_call_error_when_no_response():
    def handler(request):
        raise httpx.ConnectError("연결 실패")

    with pytest.raises(InternalCallError):
        make_http(handler, retry_count=0).get_json("/x")
