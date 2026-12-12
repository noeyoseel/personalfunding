"""회원 경로(MemberRouter): 회원 탈퇴."""
from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Response

from app.application.models import ErrorResponse

from .security import current_member_id

if TYPE_CHECKING:
    from app.container import MemberContainer


def create_member_router(get_container: "Callable[[], MemberContainer]") -> APIRouter:
    """회원 탈퇴 경로를 가진 라우터를 만듦."""
    router = APIRouter(tags=["Member"])

    @router.delete(
        "/api/v1/members/me",
        status_code=204,
        response_class=Response,
        responses={401: {"model": ErrorResponse}},
        operation_id="withdrawMember",
        summary="회원 탈퇴",
    )
    def withdraw_member(member_id: str = Depends(current_member_id)) -> Response:
        """Gateway가 넣은 회원 ID로 탈퇴를 처리함. 이미 탈퇴했어도 204 (operationId: withdrawMember)."""
        get_container().withdrawal_service.withdraw(member_id)
        return Response(status_code=204)

    return router
