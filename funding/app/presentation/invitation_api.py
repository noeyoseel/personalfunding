"""친구용 API 라우터(7개). 인증 없이 초대 토큰으로 접근하며 응답에 noindex 헤더를 붙임."""

from fastapi import APIRouter, Depends, Header, Response

from app.application.funding_services import FundingServices
from app.application.models import (
    AmountCheckRequest,
    AmountCheckResponse,
    InvitationEventRequest,
    InvitationReceiverResponse,
    InvitationSummaryResponse,
    MyReportResponse,
    ReportCreateRequest,
    ReportCreateResponse,
    ReportUpdateRequest,
    ReportUpdateResponse,
)
from app.presentation.funding_api import get_services

INVITATION_PATH_PREFIX = "/api/v1/invitations"  # 친구용 경로 접두
NOINDEX_HEADER = "X-Robots-Tag"  # 초대 링크를 검색 결과에 노출하지 않음(NFR-10)
NOINDEX_VALUE = "noindex, nofollow"


def mark_noindex(response: Response) -> None:
    """친구용 응답에 검색 제외 헤더를 붙이는 의존성."""
    response.headers[NOINDEX_HEADER] = NOINDEX_VALUE


router = APIRouter(prefix=INVITATION_PATH_PREFIX, tags=["invitation"], dependencies=[Depends(mark_noindex)])


@router.get("/{invite_token}", response_model=InvitationSummaryResponse)
def get_invitation_summary(
    invite_token: str, services: FundingServices = Depends(get_services)
) -> InvitationSummaryResponse:
    """친구용 초대 요약."""
    return services.invitation.get_summary(invite_token)


@router.post("/{invite_token}/amount-check", response_model=AmountCheckResponse)
def check_contribution_amount(
    invite_token: str, body: AmountCheckRequest, services: FundingServices = Depends(get_services)
) -> AmountCheckResponse:
    """보탤 금액 확인 필요 여부."""
    return services.invitation.check_amount(invite_token, body)


@router.get("/{invite_token}/receiver", response_model=InvitationReceiverResponse)
def get_invitation_receiver(
    invite_token: str, services: FundingServices = Depends(get_services)
) -> InvitationReceiverResponse:
    """받을 곳 보기."""
    return services.receiver.reveal_receiver(invite_token)


@router.post("/{invite_token}/reports", response_model=ReportCreateResponse, status_code=201)
def create_report(
    invite_token: str,
    body: ReportCreateRequest,
    response: Response,
    services: FundingServices = Depends(get_services),
) -> ReportCreateResponse:
    """보냈어요 신고. 같은 신고 ID를 다시 보내면 200으로 기존 결과를 돌려줌."""
    result, created = services.participation.create_report(invite_token, body)
    response.status_code = 201 if created else 200
    return result


@router.get("/{invite_token}/reports/{report_id}", response_model=MyReportResponse)
def get_my_report(
    invite_token: str,
    report_id: str,
    x_edit_token: str = Header(default=""),
    services: FundingServices = Depends(get_services),
) -> MyReportResponse:
    """내 신고 보기."""
    return services.participation.get_my_report(invite_token, report_id, x_edit_token)


@router.patch("/{invite_token}/reports/{report_id}", response_model=ReportUpdateResponse)
def update_my_report(
    invite_token: str,
    report_id: str,
    body: ReportUpdateRequest,
    x_edit_token: str = Header(default=""),
    services: FundingServices = Depends(get_services),
) -> ReportUpdateResponse:
    """내 신고 고치기."""
    return services.participation.update_my_report(invite_token, report_id, x_edit_token, body)


@router.post("/{invite_token}/events", status_code=202)
def record_invitation_event(
    invite_token: str, body: InvitationEventRequest, services: FundingServices = Depends(get_services)
) -> Response:
    """친구 화면 이벤트 기록. 항상 202."""
    services.invitation.record_event(invite_token, body)
    return Response(status_code=202)
