"""인증 경로(AuthRouter): 카카오 로그인."""
from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter

from app.application.models import ErrorResponse, KakaoLoginRequest, KakaoLoginResponse

if TYPE_CHECKING:
    from app.container import MemberContainer


def create_auth_router(get_container: "Callable[[], MemberContainer]") -> APIRouter:
    """카카오 로그인 경로를 가진 라우터를 만듦."""
    router = APIRouter(tags=["Auth"])

    @router.post(
        "/api/v1/members/auth/kakao",
        response_model=KakaoLoginResponse,
        responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
        operation_id="loginWithKakao",
        summary="카카오 로그인·자체 토큰 발급·이동 화면 결정",
    )
    def login_with_kakao(request: KakaoLoginRequest) -> KakaoLoginResponse:
        """허용 redirectUri를 확인한 뒤 서비스에 로그인 처리를 맡김 (operationId: loginWithKakao)."""
        container = get_container()
        container.redirect_policy.verify(request.redirect_uri)
        return container.auth_service.login_with_kakao(request)

    return router
