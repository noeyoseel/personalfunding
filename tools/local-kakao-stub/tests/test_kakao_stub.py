"""대역이 member 어댑터가 기대하는 응답 형식을 내는지 실제 소켓으로 확인하고, member 어댑터와의 맞물림도 확인함."""
import http.client
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kakao_stub import StubConfig, code_for, load_profiles, make_handler  # noqa: E402

REDIRECT = "http://localhost:3000/auth/kakao/callback"


@pytest.fixture
def stub():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(StubConfig((REDIRECT,))))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def call(port, method, path, headers=None, form=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    body = urlencode(form).encode() if form is not None else None
    conn.request(method, path, body=body, headers={**(headers or {}), **({"Content-Type": "application/x-www-form-urlencoded"} if form is not None else {})})
    reply = conn.getresponse()
    raw = reply.read()
    return reply.status, dict(reply.getheaders()), (json.loads(raw) if raw else {})


def test_token_then_user_me_returns_seed_member(stub):
    status, _, token = call(stub, "POST", "/oauth/token", form={"grant_type": "authorization_code", "code": code_for("test-kakao-0101")})
    assert status == 200 and token["access_token"]
    status, _, me = call(stub, "GET", "/v2/user/me", {"Authorization": f"Bearer {token['access_token']}"})
    assert status == 200 and me["id"] == "test-kakao-0101" and me["kakao_account"]["profile"]["nickname"]


@pytest.mark.parametrize("code", ["", "garbage", "local-"])
def test_invalid_code_is_400(stub, code):
    status, _, body = call(stub, "POST", "/oauth/token", form={"grant_type": "authorization_code", "code": code})
    assert status == 400 and "access_token" not in body


def test_invalid_access_token_is_401(stub):
    assert call(stub, "GET", "/v2/user/me", {"Authorization": "Bearer nope"})[0] == 401


def test_unlink_requires_admin_key_header(stub):
    assert call(stub, "POST", "/v1/user/unlink", {"Authorization": "KakaoAK k"}, {"target_id_type": "user_id", "target_id": "x1"})[2] == {"id": "x1"}
    assert call(stub, "POST", "/v1/user/unlink", form={"target_id": "x1"})[0] == 401


def test_authorize_redirects_with_code_and_state_only_to_allowed_uri(stub):
    status, headers, _ = call(stub, "GET", "/oauth/authorize?" + urlencode({"redirect_uri": REDIRECT, "state": "s1"}))
    location = urlsplit(headers["Location"])
    assert status == 302 and f"{location.scheme}://{location.netloc}{location.path}" == REDIRECT
    assert "code=local-test-kakao-0101" in location.query and "state=s1" in location.query
    assert call(stub, "GET", "/oauth/authorize?" + urlencode({"redirect_uri": "http://evil.example/cb"}))[0] == 400


def test_member_kakao_adapter_works_against_stub(stub):
    """member의 KakaoOAuthGateway(운영 코드 그대로)가 대역 주소만으로 로그인 정보를 얻는지 확인함."""
    member_root = Path(__file__).resolve().parents[3] / "member"
    if not (member_root / "app").exists():
        pytest.skip("member 소스 없음")
    sys.path.insert(0, str(member_root))
    try:
        import httpx
        from app.infrastructure.kakao_oauth_gateway import KakaoOAuthGateway
    except ImportError:
        pytest.skip("member 의존성(httpx) 없음")
    finally:
        sys.path.remove(str(member_root))
    base = f"http://127.0.0.1:{stub}"
    gateway = KakaoOAuthGateway("any-key", "", "any-admin", base, base, 2.0, 0, httpx.Client)
    profile = gateway.fetch_user_profile(code_for("test-kakao-0101"), REDIRECT)
    assert profile.kakao_member_no == "test-kakao-0101"
    assert gateway.unlink("test-kakao-0101") is True


def test_load_profiles_reads_seed_member_nicknames():
    seed = Path(__file__).resolve().parents[3] / "test-data" / "seed" / "01-member.sql"
    profiles = load_profiles(str(seed))
    assert profiles["test-kakao-0101"] == "민지" and profiles["test-kakao-0105"] == "유나" and len(profiles) >= 13
    assert load_profiles("") == {} and load_profiles(str(seed) + ".none") == {}


def test_user_me_returns_seed_nickname_and_default_for_unknown_member():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(StubConfig((REDIRECT,), profiles={"test-kakao-0101": "민지"})))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        nicknames = {}
        for member_no in ("test-kakao-0101", "test-kakao-9999"):
            _, _, token = call(port, "POST", "/oauth/token", form={"grant_type": "authorization_code", "code": code_for(member_no)})
            _, _, me = call(port, "GET", "/v2/user/me", {"Authorization": f"Bearer {token['access_token']}"})
            nicknames[member_no] = me["kakao_account"]["profile"]["nickname"]
        assert nicknames == {"test-kakao-0101": "민지", "test-kakao-9999": "로컬회원"}
    finally:
        server.shutdown()
