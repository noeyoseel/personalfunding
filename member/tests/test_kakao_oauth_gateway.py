"""KakaoOAuthGateway 테스트. 카카오 서버는 httpx MockTransport로 대신함(실호출 통합 테스트는 크리덴셜 없어 생략)."""
import httpx
import pytest

from app.application.models import MemberError
from app.infrastructure.kakao_oauth_gateway import KakaoOAuthGateway


def make_gateway(handler, retry_count=1, client_secret="secret-value"):
    shared = httpx.Client(transport=httpx.MockTransport(handler))
    return KakaoOAuthGateway("rest-key", client_secret, "admin-key", "https://kauth.test", "https://kapi.test/",
                             2.0, retry_count, lambda: shared)


def ok_handler(request):
    if request.url.path == "/oauth/token":
        return httpx.Response(200, json={"access_token": "kakao-token"})
    return httpx.Response(200, json={"id": 123456789, "kakao_account": {"profile": {"nickname": "민지"}}})


def test_fetch_user_profile_exchanges_code_then_reads_user():
    seen = []

    def handler(request):
        seen.append(request)
        return ok_handler(request)

    profile = make_gateway(handler).fetch_user_profile("the-code", "http://localhost:3000/cb")
    assert (profile.kakao_member_no, profile.nickname) == ("123456789", "민지")
    token_form = dict(httpx.QueryParams(seen[0].read().decode()))
    assert token_form["grant_type"] == "authorization_code" and token_form["code"] == "the-code"
    assert token_form["client_id"] == "rest-key" and token_form["redirect_uri"] == "http://localhost:3000/cb"
    assert token_form["client_secret"] == "secret-value"
    assert seen[1].headers["Authorization"] == "Bearer kakao-token"


def test_client_secret_is_omitted_when_blank():
    seen = []

    def handler(request):
        seen.append(request)
        return ok_handler(request)

    make_gateway(handler, client_secret="").fetch_user_profile("c", "r")
    assert "client_secret" not in seen[0].read().decode()


def test_nickname_falls_back_to_properties_and_none_when_absent():
    def with_properties(request):
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "t"})
        return httpx.Response(200, json={"id": 1, "properties": {"nickname": "속성닉"}})

    def without_nickname(request):
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "t"})
        return httpx.Response(200, json={"id": 1, "kakao_account": {}})

    assert make_gateway(with_properties).fetch_user_profile("c", "r").nickname == "속성닉"
    assert make_gateway(without_nickname).fetch_user_profile("c", "r").nickname is None


def test_kakao_4xx_on_token_exchange_means_invalid_auth_code_without_retry():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(400, json={"error": "invalid_grant"})

    with pytest.raises(MemberError) as error:
        make_gateway(handler).fetch_user_profile("c", "r")
    assert (error.value.code, error.value.status_code) == ("INVALID_AUTH_CODE", 400)
    assert len(calls) == 1


def test_user_info_4xx_means_invalid_auth_code():
    def handler(request):
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "t"})
        return httpx.Response(401, json={"msg": "no"})

    with pytest.raises(MemberError) as error:
        make_gateway(handler).fetch_user_profile("c", "r")
    assert error.value.code == "INVALID_AUTH_CODE"


@pytest.mark.parametrize("failure", ["timeout", "5xx"])
def test_persistent_failure_after_retry_is_kakao_unavailable(failure):
    calls = []

    def handler(request):
        calls.append(1)
        if failure == "timeout":
            raise httpx.ConnectTimeout("시간 초과")
        return httpx.Response(502)

    with pytest.raises(MemberError) as error:
        make_gateway(handler).fetch_user_profile("c", "r")
    assert (error.value.code, error.value.status_code) == ("KAKAO_UNAVAILABLE", 503)
    assert len(calls) == 2


def test_unlink_posts_admin_key_and_returns_true_on_200():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"id": 1})

    assert make_gateway(handler).unlink("123") is True
    assert seen[0].headers["Authorization"] == "KakaoAK admin-key"
    assert dict(httpx.QueryParams(seen[0].read().decode())) == {"target_id_type": "user_id", "target_id": "123"}


@pytest.mark.parametrize("response", [httpx.Response(400), httpx.Response(500)])
def test_unlink_failure_returns_false_without_raising(response):
    assert make_gateway(lambda request: response).unlink("123") is False


def test_failure_log_does_not_contain_secrets(caplog):
    def handler(request):
        raise httpx.ConnectTimeout("https://kauth.test/oauth/token?code=the-code")

    with caplog.at_level("WARNING"), pytest.raises(MemberError):
        make_gateway(handler).fetch_user_profile("the-code", "r")
    assert "the-code" not in caplog.text and "secret-value" not in caplog.text
