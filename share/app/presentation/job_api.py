"""내부 주기 작업 경로(JobRouter). Gateway에 노출하지 않으며 내부 호출 토큰이 필요함."""
from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter, Header

from app.application.models import ErrorResponse, PhotoCleanupJobResponse

if TYPE_CHECKING:
    from app.container import ShareContainer


def create_job_router(get_container: "Callable[[], ShareContainer]") -> APIRouter:
    """사진 정리 주기 작업 경로를 가진 라우터를 만듦."""
    router = APIRouter(tags=["InternalJob"])

    @router.post("/internal/v1/share/jobs/photo-cleanup", response_model=PhotoCleanupJobResponse,
                 responses={401: {"model": ErrorResponse}}, operation_id="cleanupPhotos",
                 summary="사진·마무리 카드 정리(주기 작업)")
    def cleanup_photos(x_internal_token: str | None = Header(default=None)) -> PhotoCleanupJobResponse:
        """내부 호출 토큰을 확인한 뒤 사진·카드 정리를 실행함 (operationId: cleanupPhotos)."""
        container = get_container()
        container.internal_guard.verify(x_internal_token)
        return container.photo_cleanup_service.cleanup_photos(container.cleanup_options)

    return router
