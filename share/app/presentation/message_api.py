"""문구 경로(MessageRouter)와 공유 기록 경로(ShareEventRouter)."""
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.application.models import (
    ClosingCardPhraseListResponse,
    ErrorResponse,
    InviteMessageListResponse,
    ShareEventRequest,
)

from .security import current_member_id

if TYPE_CHECKING:
    from app.container import ShareContainer


def create_message_router(get_container: "Callable[[], ShareContainer]") -> APIRouter:
    """초대 문구·인사 문구·공유 기록 경로를 가진 라우터를 만듦."""
    router = APIRouter(prefix="/api/v1/share", tags=["Message", "ShareEvent"])

    @router.get("/invite-messages", response_model=InviteMessageListResponse,
                responses={401: {"model": ErrorResponse}}, operation_id="listInviteMessages",
                summary="초대 문구 목록 조회")
    def list_invite_messages(_member_id: Annotated[str, Depends(current_member_id)],
                             occasion: Literal["BIRTHDAY"] = Query(default="BIRTHDAY")) -> InviteMessageListResponse:
        """미리 써 둔 초대 문구 목록을 돌려줌 (operationId: listInviteMessages)."""
        return get_container().message_service.list_invite_messages(occasion)

    @router.get("/closing-card-phrases", response_model=ClosingCardPhraseListResponse,
                responses={401: {"model": ErrorResponse}}, operation_id="listClosingCardPhrases",
                summary="마무리 카드 인사 문구 목록 조회")
    def list_closing_card_phrases(
            _member_id: Annotated[str, Depends(current_member_id)]) -> ClosingCardPhraseListResponse:
        """미리 써 둔 인사 문구 목록을 돌려줌 (operationId: listClosingCardPhrases)."""
        return get_container().message_service.list_closing_card_phrases()

    @router.post("/events", status_code=202, response_class=Response,
                 responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
                 operation_id="recordShareEvent", summary="공유 기록 저장")
    def record_share_event(request: ShareEventRequest,
                           _member_id: Annotated[str, Depends(current_member_id)]) -> Response:
        """공유 지표 1줄을 기록함 (operationId: recordShareEvent). 회원 ID는 기록하지 않음."""
        get_container().share_event_service.record_share_event(request)
        return Response(status_code=202)

    return router
