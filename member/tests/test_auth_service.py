"""AuthService(카카오 로그인) 업무 흐름 테스트. 행위 계약 member/카카오로그인.spec.ts 분기를 따름."""
import pytest

from app.application.models import FundingUnavailableError, KakaoLoginRequest, MemberError
from app.application.services import AuthService
from app.domain.member import ActiveFundingSummary, KakaoUserProfile

from .fakes import (
    NOW,
    FakeClock,
    FakeFundingClient,
    FakeKakaoAuth,
    FakeMemberRepository,
    FakeTokenIssuer,
    kakao_error,
    make_member,
)

REQUEST = KakaoLoginRequest(code="auth-code", redirect_uri="http://localhost:3000/auth/kakao/callback")


def build(members=None, kakao=None, funding=None):
    repo, issuer = FakeMemberRepository(members), FakeTokenIssuer()
    kakao, funding = kakao or FakeKakaoAuth(), funding or FakeFundingClient()
    return AuthService(kakao, repo, issuer, funding, FakeClock()), repo, issuer, kakao, funding


def test_first_login_creates_member_and_issues_token():
    """회원 없음: 신규 회원을 만들고 그 회원 ID로 토큰을 발급함."""
    service, repo, issuer, _, _ = build()
    response = service.login_with_kakao(REQUEST)
    created = next(c[1] for c in repo.calls if c[0] == "add")
    assert issuer.calls == [created.member_id]
    assert (response.nickname, response.token_type, response.expires_in) == ("민지", "Bearer", 604800)
    assert response.access_token == f"token-for-{created.member_id}"


def test_returning_login_updates_nickname_and_last_login_without_creating():
    """회원 있음: 닉네임·마지막 로그인 시각을 갱신하고 새로 만들지 않음."""
    existing = make_member(nickname="옛이름")
    service, repo, _, _, _ = build(members=[existing])
    response = service.login_with_kakao(REQUEST)
    assert [c[0] for c in repo.calls if c[0] in ("add", "update_login")] == ["update_login"]
    assert ("update_login", existing.member_id, "민지", NOW) in repo.calls
    assert response.nickname == "민지"


def test_kakao_unavailable_is_propagated_and_nothing_is_saved():
    """카카오 연결 실패는 KAKAO_UNAVAILABLE(503)로 올라오고 회원을 저장하지 않음."""
    service, repo, issuer, _, _ = build(kakao=FakeKakaoAuth(error=kakao_error("KAKAO_UNAVAILABLE", 503)))
    with pytest.raises(MemberError) as error:
        service.login_with_kakao(REQUEST)
    assert (error.value.code, error.value.status_code) == ("KAKAO_UNAVAILABLE", 503)
    assert repo.calls == [] and issuer.calls == []


def test_invalid_auth_code_is_propagated():
    service, *_ = build(kakao=FakeKakaoAuth(error=kakao_error("INVALID_AUTH_CODE", 400)))
    with pytest.raises(MemberError) as error:
        service.login_with_kakao(REQUEST)
    assert (error.value.code, error.value.status_code) == ("INVALID_AUTH_CODE", 400)


@pytest.mark.parametrize("nickname", [None, "", "  "])
def test_missing_nickname_raises_consent_required_before_touching_repository(nickname):
    """닉네임 동의 누락: 400 NICKNAME_CONSENT_REQUIRED, 저장소 · 토큰 발급 호출 없음."""
    service, repo, issuer, _, _ = build(kakao=FakeKakaoAuth(profile=KakaoUserProfile("1001", nickname)))
    with pytest.raises(MemberError) as error:
        service.login_with_kakao(REQUEST)
    assert (error.value.code, error.value.status_code) == ("NICKNAME_CONSENT_REQUIRED", 400)
    assert repo.calls == [] and issuer.calls == []


@pytest.mark.parametrize("route,funding_id", [("FUNDING_HOME", "f-1"), ("CLOSED_CORRECTION", "f-2")])
def test_active_funding_route_and_id_are_returned_as_is(route, funding_id):
    """funding 응답 정상: nextRoute와 fundingId를 funding 값 그대로 돌려줌."""
    funding = FakeFundingClient(ActiveFundingSummary(funding_id, "OPEN", route))
    response = build(funding=funding)[0].login_with_kakao(REQUEST)
    assert (response.next_route, response.funding_id) == (route, funding_id)


def test_no_active_funding_returns_gift_create_without_funding_id():
    response = build()[0].login_with_kakao(REQUEST)
    assert (response.next_route, response.funding_id) == ("GIFT_CREATE", None)


def test_funding_failure_keeps_login_successful_with_gift_create():
    """funding 조회 실패: 로그인은 성공하고 이동 화면은 GIFT_CREATE."""
    funding = FakeFundingClient(active_error=FundingUnavailableError("시간 초과"))
    service, _, issuer, _, _ = build(funding=funding)
    response = service.login_with_kakao(REQUEST)
    assert (response.next_route, response.funding_id) == ("GIFT_CREATE", None)
    assert len(issuer.calls) == 1 and response.access_token


def test_funding_failure_warning_log_has_member_id_only(caplog):
    """조회 실패 경고 로그에는 회원 ID만 있고 닉네임 · 카카오 회원 번호가 없음."""
    funding = FakeFundingClient(active_error=FundingUnavailableError("시간 초과"))
    service, *_ = build(funding=funding)
    with caplog.at_level("WARNING"):
        service.login_with_kakao(REQUEST)
    assert "member_id=" in caplog.text and "민지" not in caplog.text and "1001" not in caplog.text
