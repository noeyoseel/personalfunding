"""마무리 카드 경로(ClosingCardRouter)."""
import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse

from app.application.models import ClosingCardResponse, ClosingCardSaveRequest, ErrorResponse, ShareError

from .security import current_member_id

if TYPE_CHECKING:
    from app.container import ShareContainer

ROBOTS_NOINDEX = "noindex"


def create_closing_card_router(get_container: "Callable[[], ShareContainer]") -> APIRouter:
    """마무리 카드 저장·조회 경로를 가진 라우터를 만듦."""
    router = APIRouter(prefix="/api/v1/share", tags=["ClosingCard"])

    @router.put("/fundings/{funding_id}/closing-card", response_model=ClosingCardResponse,
                responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse},
                           404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
                           422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
                operation_id="saveClosingCard", summary="마무리 카드 저장(만들기·바꾸기)")
    def save_closing_card(funding_id: uuid.UUID, request: ClosingCardSaveRequest,
                          member_id: Annotated[str, Depends(current_member_id)]) -> ClosingCardResponse:
        """마무리 카드를 저장함 (operationId: saveClosingCard)."""
        return get_container().closing_card_service.save_closing_card(member_id, str(funding_id), request)

    @router.get("/invitations/{invite_token}/closing-card", response_model=ClosingCardResponse,
                responses={404: {"model": ErrorResponse}}, operation_id="getClosingCardByInvitation",
                summary="초대 링크 화면의 마무리 카드 조회(친구용)")
    def get_closing_card_by_invitation(
            invite_token: Annotated[str, Path(max_length=128)]) -> JSONResponse:
        """친구용 카드 조회 (operationId: getClosingCardByInvitation). 없으면 CLOSING_CARD_NOT_FOUND(404)."""
        card = get_container().closing_card_service.get_closing_card_by_invitation(invite_token)
        if card is None:
            raise ShareError("CLOSING_CARD_NOT_FOUND", "아직 마무리 카드가 없어요", 404)
        return JSONResponse(card.model_dump(by_alias=True), headers={"X-Robots-Tag": ROBOTS_NOINDEX})

    return router
