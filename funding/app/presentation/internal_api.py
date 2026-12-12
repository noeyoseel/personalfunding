"""내부 API 라우터(11개). 서비스 간 호출 토큰과 주기 작업 호출용이며 Gateway에 노출하지 않음."""

from collections.abc import Callable

from fastapi import APIRouter, Depends, Query

from app.application.funding_services import FundingServices
from app.application.models import (
    ActiveFundingResponse,
    CloseExpiredJobResponse,
    FundingStatusChangeRequest,
    FundingStatusChangeResponse,
    MemberDeletionRequest,
    MemberDeletionResponse,
    PhotoKeyStatusRequest,
    PhotoKeyStatusResponse,
    PublicSummaryResponse,
    PurgeExpiredJobResponse,
    PurgeReceiversJobResponse,
)
from app.presentation.funding_api import get_services
from app.presentation.security import operator_id


def create_internal_router(guard: Callable[..., None]) -> APIRouter:
    """내부 토큰 검사기를 모든 경로의 의존성으로 거는 내부 라우터를 만듦."""
    router = APIRouter(prefix="/internal/v1/fundings", tags=["internal"], dependencies=[Depends(guard)])

    @router.get("/active", response_model=ActiveFundingResponse)
    def get_active_funding(
        member_id: str = Query(alias="memberId"), services: FundingServices = Depends(get_services)
    ) -> ActiveFundingResponse:
        """로그인 직후 이동 대상."""
        return services.query.get_active_funding(member_id)

    @router.get("/invitations/{invite_token}/public-summary", response_model=PublicSummaryResponse)
    def get_public_summary_by_invite_token(
        invite_token: str, services: FundingServices = Depends(get_services)
    ) -> PublicSummaryResponse:
        """초대 토큰으로 share 전용 공개 요약."""
        return services.query.get_public_summary_by_invite_token(invite_token)

    @router.post("/photo-key-status", response_model=PhotoKeyStatusResponse)
    def get_photo_key_status(
        body: PhotoKeyStatusRequest, services: FundingServices = Depends(get_services)
    ) -> PhotoKeyStatusResponse:
        """사진 키 · 펀딩 존재 일괄 조회."""
        return services.query.get_photo_key_status(body)

    @router.post("/member-deletions", response_model=MemberDeletionResponse)
    def delete_member_fundings(
        body: MemberDeletionRequest, services: FundingServices = Depends(get_services)
    ) -> MemberDeletionResponse:
        """탈퇴 회원 펀딩 삭제."""
        return services.retention.delete_member_fundings(body)

    @router.post("/jobs/close-expired", response_model=CloseExpiredJobResponse)
    def close_expired_fundings(services: FundingServices = Depends(get_services)) -> CloseExpiredJobResponse:
        """마감 일괄 종료."""
        return services.job.close_expired()

    @router.post("/jobs/purge-receivers", response_model=PurgeReceiversJobResponse)
    def purge_expired_receivers(services: FundingServices = Depends(get_services)) -> PurgeReceiversJobResponse:
        """받을 곳 기한 삭제."""
        return services.job.purge_receivers()

    @router.post("/jobs/purge-expired", response_model=PurgeExpiredJobResponse)
    def purge_expired_fundings(services: FundingServices = Depends(get_services)) -> PurgeExpiredJobResponse:
        """보관 기간 정리."""
        return services.retention.purge_expired()

    @router.get("/{funding_id}/public-summary", response_model=PublicSummaryResponse)
    def get_public_summary_by_funding_id(
        funding_id: str, services: FundingServices = Depends(get_services)
    ) -> PublicSummaryResponse:
        """펀딩 ID로 share 전용 공개 요약."""
        return services.query.get_public_summary_by_funding_id(funding_id)

    @router.post("/{funding_id}/pause", response_model=FundingStatusChangeResponse)
    def pause_funding(
        funding_id: str,
        body: FundingStatusChangeRequest,
        operator: str = Depends(operator_id),
        services: FundingServices = Depends(get_services),
    ) -> FundingStatusChangeResponse:
        """운영자 멈춤."""
        return services.funding.pause(funding_id, operator, body)

    @router.post("/{funding_id}/resume", response_model=FundingStatusChangeResponse)
    def resume_funding(
        funding_id: str,
        body: FundingStatusChangeRequest,
        operator: str = Depends(operator_id),
        services: FundingServices = Depends(get_services),
    ) -> FundingStatusChangeResponse:
        """운영자 되돌리기."""
        return services.funding.resume(funding_id, operator, body)

    return router
