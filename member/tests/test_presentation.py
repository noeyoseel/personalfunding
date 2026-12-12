"""member API 경로·오류 응답 테스트. 가짜 포트로 조립한 컨테이너를 create_app에 주입함."""
import pytest
from fastapi.testclient import TestClient

from app.application.models import ApiConfig, DeletionRetryOptions, FundingUnavailableError, MemberError
from app.application.services import AuthService, DeletionRetryService, WithdrawalService
from app.container import MemberContainer
from app.domain.member import ActiveFundingSummary, PendingDeletion
from app.presentation.api import create_app
from app.presentation.security import InternalTokenGuard, RedirectUriAllowList

from .fakes import (
    MEMBER_ID,
    NOW,
    FakeClock,
    FakeFundingClient,
    FakeKakaoAuth,
    FakeMemberRepository,
    FakePendingDeletionRepository,
    FakeTokenIssuer,
    FakeUnitOfWork,
    kakao_error,
    make_member,
)

REDIRECT = "http://localhost:3000/auth/kakao/callback"
INTERNAL_TOKEN = "test-internal-token"
BODY = {"code": "auth-code", "redirectUri": REDIRECT, "state": "6c1f0e9a2b"}


def client(members=None, kakao=None, funding=None, pendings=None):
    repo, pending, uow = FakeMemberRepository(members), FakePendingDeletionRepository(pendings), FakeUnitOfWork()
    kakao, funding, clock = kakao or FakeKakaoAuth(), funding or FakeFundingClient(), FakeClock()
    container = MemberContainer(
        auth_service=AuthService(kakao, repo, FakeTokenIssuer(), funding, clock),
        withdrawal_service=WithdrawalService(repo, pending, funding, kakao, uow, clock),
        deletion_retry_service=DeletionRetryService(pending, funding, uow, clock),
        internal_guard=InternalTokenGuard(INTERNAL_TOKEN, "INTERNAL_TOKEN_INVALID"),
        redirect_policy=RedirectUriAllowList([REDIRECT]),
        retry_options=DeletionRetryOptions(100, 12),
    )
    return TestClient(create_app(container, ApiConfig())), repo, pending


class TestLogin:
    def test_success_returns_camel_case_body_with_no_store(self):
        api, *_ = client()
        response = api.post("/api/v1/members/auth/kakao", json=BODY)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        body = response.json()
        assert set(body) == {"accessToken", "tokenType", "expiresIn", "nickname", "nextRoute", "fundingId"}
        assert (body["tokenType"], body["expiresIn"], body["nextRoute"], body["fundingId"]) == (
            "Bearer", 604800, "GIFT_CREATE", None)

    def test_active_funding_is_reflected(self):
        api, *_ = client(funding=FakeFundingClient(ActiveFundingSummary("f-1", "OPEN", "FUNDING_HOME")))
        body = api.post("/api/v1/members/auth/kakao", json=BODY).json()
        assert (body["nextRoute"], body["fundingId"]) == ("FUNDING_HOME", "f-1")

    @pytest.mark.parametrize("payload", [{}, {"code": "x"}, {"redirectUri": REDIRECT}, {**BODY, "code": ""},
                                         {**BODY, "state": "bad state!"}, {"code": 1, "redirectUri": REDIRECT}])
    def test_validation_failure_returns_422_without_echoing_input(self, payload):
        response = client()[0].post("/api/v1/members/auth/kakao", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_FAILED" and body["details"]
        assert "bad state" not in response.text

    def test_not_json_returns_422(self):
        response = client()[0].post("/api/v1/members/auth/kakao", content="not json",
                                    headers={"content-type": "application/json"})
        assert (response.status_code, response.json()["code"]) == (422, "VALIDATION_FAILED")

    def test_unlisted_redirect_uri_returns_400_before_calling_kakao(self):
        kakao = FakeKakaoAuth()
        response = client(kakao=kakao)[0].post("/api/v1/members/auth/kakao",
                                               json={**BODY, "redirectUri": "https://evil.example/cb"})
        assert (response.status_code, response.json()["code"]) == (400, "INVALID_REDIRECT_URI")
        assert kakao.calls == []

    @pytest.mark.parametrize("code,status", [("KAKAO_UNAVAILABLE", 503), ("INVALID_AUTH_CODE", 400)])
    def test_kakao_errors_map_to_status_and_code(self, code, status):
        api, *_ = client(kakao=FakeKakaoAuth(error=kakao_error(code, status)))
        response = api.post("/api/v1/members/auth/kakao", json=BODY)
        assert (response.status_code, response.json()["code"]) == (status, code)

    def test_nickname_missing_returns_400(self):
        from app.domain.member import KakaoUserProfile
        api, *_ = client(kakao=FakeKakaoAuth(profile=KakaoUserProfile("1001", None)))
        response = api.post("/api/v1/members/auth/kakao", json=BODY)
        assert (response.status_code, response.json()["code"]) == (400, "NICKNAME_CONSENT_REQUIRED")

    def test_funding_failure_still_logs_in(self):
        api, *_ = client(funding=FakeFundingClient(active_error=FundingUnavailableError("x")))
        response = api.post("/api/v1/members/auth/kakao", json=BODY)
        assert (response.status_code, response.json()["nextRoute"]) == (200, "GIFT_CREATE")


class TestWithdraw:
    def test_returns_204_and_deletes_member(self):
        api, repo, pending = client([make_member()])
        response = api.delete("/api/v1/members/me", headers={"X-Member-Id": MEMBER_ID})
        assert response.status_code == 204 and response.content == b""
        assert MEMBER_ID not in repo.members and pending.pendings == {}

    def test_already_withdrawn_is_204(self):
        response = client()[0].delete("/api/v1/members/me", headers={"X-Member-Id": MEMBER_ID})
        assert response.status_code == 204

    @pytest.mark.parametrize("headers", [{}, {"X-Member-Id": "not-a-uuid"}])
    def test_missing_or_malformed_member_id_returns_401(self, headers):
        response = client([make_member()])[0].delete("/api/v1/members/me", headers=headers)
        assert (response.status_code, response.json()["code"]) == (401, "UNAUTHORIZED")

    def test_funding_failure_still_204(self):
        api, _, pending = client([make_member()], funding=FakeFundingClient(delete_error=True))
        assert api.delete("/api/v1/members/me", headers={"X-Member-Id": MEMBER_ID}).status_code == 204
        assert pending.pendings[MEMBER_ID].attempt_count == 1


class TestDeletionRetryJob:
    PATH = "/internal/v1/members/jobs/deletion-retry"

    def test_returns_counts(self):
        api, *_ = client(pendings=[PendingDeletion("m1", NOW, 0, None)])
        response = api.post(self.PATH, headers={"X-Internal-Token": INTERNAL_TOKEN})
        assert response.status_code == 200
        assert response.json() == {"succeeded": 1, "failed": 0, "remaining": 0}

    @pytest.mark.parametrize("headers", [{}, {"X-Internal-Token": "wrong"}, {"X-Internal-Token": ""}])
    def test_bad_token_returns_401(self, headers):
        pending = [PendingDeletion("m1", NOW, 0, None)]
        api, _, repo = client(pendings=pending)
        response = api.post(self.PATH, headers=headers)
        assert (response.status_code, response.json()["code"]) == (401, "INTERNAL_TOKEN_INVALID")
        assert "m1" in repo.pendings  # 인증 실패 시 처리하지 않음

    def test_empty_expected_token_rejects_everything(self):
        """기대 토큰이 비어 있으면 빈 토큰도 통과시키지 않음."""
        for given in ("", None):
            with pytest.raises(MemberError):
                InternalTokenGuard("", "INTERNAL_TOKEN_INVALID").verify(given)


def test_openapi_lists_the_three_designed_operations():
    """API 설계서의 3개 operationId가 모두 노출됨."""
    paths = client()[0].get("/openapi.json").json()["paths"]
    operations = {op["operationId"] for item in paths.values() for op in item.values()}
    assert {"loginWithKakao", "withdrawMember", "retryPendingDeletions"} <= operations
