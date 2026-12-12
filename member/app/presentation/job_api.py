"""내부 주기 작업 경로(JobRouter). Gateway에 노출하지 않으며 내부 호출 토큰이 필요함."""
from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter, Header

from app.application.models import DeletionRetryJobResponse, ErrorResponse

if TYPE_CHECKING:
    from app.container import MemberContainer


def create_job_router(get_container: "Callable[[], MemberContainer]") -> APIRouter:
    """삭제 재요청 주기 작업 경로를 가진 라우터를 만듦."""
    router = APIRouter(tags=["InternalJob"])

    @router.post(
        "/internal/v1/members/jobs/deletion-retry",
        response_model=DeletionRetryJobResponse,
        responses={401: {"model": ErrorResponse}},
        operation_id="retryPendingDeletions",
        summary="삭제 대기 펀딩 데이터 삭제 재요청(주기 작업)",
    )
    def retry_pending_deletions(x_internal_token: str | None = Header(default=None)) -> DeletionRetryJobResponse:
        """내부 호출 토큰을 확인한 뒤 삭제 재요청을 실행함 (operationId: retryPendingDeletions)."""
        container = get_container()
        container.internal_guard.verify(x_internal_token)
        return container.deletion_retry_service.retry_pending_deletions(container.retry_options)

    return router
