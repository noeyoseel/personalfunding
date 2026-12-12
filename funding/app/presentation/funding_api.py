"""주인공용 API 라우터(14개). 요청 변환 · 서비스 호출 · 상태 코드 지정만 하고 업무 규칙은 두지 않음."""

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.application.funding_services import FundingServices
from app.application.models import (
    BurdenEstimateResponse,
    CorrectionCreateRequest,
    CorrectionResponse,
    DeadlineResponse,
    DeadlineUpdateRequest,
    FundingCreateRequest,
    FundingCreateResponse,
    FundingOpenRequest,
    FundingOpenResponse,
    FundingOwnerResponse,
    FundingReportListResponse,
    GiftResponse,
    GiftUpdateRequest,
    ManualDepositCreateRequest,
    ManualDepositResponse,
    MyFundingListResponse,
    ReceiptConfirmationResponse,
    ReceiverSummaryResponse,
    ReceiverUpdateRequest,
    RulesResponse,
    RulesUpdateRequest,
    TargetResponse,
    TargetUpdateRequest,
)
from app.presentation.security import current_member_id


def get_services(request: Request) -> FundingServices:
    """앱에 담긴 서비스 묶음 공급자를 불러 서비스 묶음을 얻음(최초 호출 때 한 번만 조립됨)."""
    services: FundingServices = request.app.state.services_provider()
    return services


router = APIRouter(prefix="/api/v1/fundings", tags=["funding"])


@router.get("", response_model=MyFundingListResponse)
def list_my_fundings(
    member_id: str = Depends(current_member_id), services: FundingServices = Depends(get_services)
) -> MyFundingListResponse:
    """내 펀딩 기록(D-09). 로그인한 주인공 본인 펀딩만 최근 순으로 돌려줌."""
    return services.query.list_my_fundings(member_id)


@router.post("", response_model=FundingCreateResponse, status_code=201)
def create_funding(
    body: FundingCreateRequest,
    response: Response,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> FundingCreateResponse:
    """펀딩 초안 만들기. 작성 중 초안이 이미 있으면 200으로 기존 초안을 돌려줌."""
    result, created = services.funding.create_funding(member_id, body)
    response.status_code = 201 if created else 200
    return result


@router.get("/{funding_id}", response_model=FundingOwnerResponse)
def get_owner_funding(
    funding_id: str, member_id: str = Depends(current_member_id), services: FundingServices = Depends(get_services)
) -> FundingOwnerResponse:
    """주인공 화면 값 조회."""
    return services.query.get_owner_funding(member_id, funding_id)


@router.patch("/{funding_id}/gift", response_model=GiftResponse)
def update_gift(
    funding_id: str,
    body: GiftUpdateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> GiftResponse:
    """선물 정보 저장."""
    return services.funding.update_gift(member_id, funding_id, body)


@router.get("/{funding_id}/burden-estimate", response_model=BurdenEstimateResponse)
def get_burden_estimate(
    funding_id: str,
    target_amount: int = Query(alias="targetAmount", ge=1),
    friend_count: int = Query(alias="friendCount", ge=1, le=50),
    usual_gift_amount: int | None = Query(default=None, alias="usualGiftAmount", ge=1),
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> BurdenEstimateResponse:
    """1인당 예상 부담액 계산."""
    return services.funding.estimate_burden(member_id, funding_id, target_amount, friend_count, usual_gift_amount)


@router.patch("/{funding_id}/target", response_model=TargetResponse)
def update_target(
    funding_id: str,
    body: TargetUpdateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> TargetResponse:
    """목표 금액 저장."""
    return services.funding.update_target(member_id, funding_id, body)


@router.put("/{funding_id}/receiver", response_model=ReceiverSummaryResponse)
def save_receiver(
    funding_id: str,
    body: ReceiverUpdateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> ReceiverSummaryResponse:
    """받을 곳 저장(암호화)."""
    return services.receiver.save_receiver(member_id, funding_id, body)


@router.patch("/{funding_id}/rules", response_model=RulesResponse)
def update_rules(
    funding_id: str,
    body: RulesUpdateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> RulesResponse:
    """처리 기준 저장."""
    return services.funding.update_rules(member_id, funding_id, body)


@router.patch("/{funding_id}/deadline", response_model=DeadlineResponse)
def update_deadline(
    funding_id: str,
    body: DeadlineUpdateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> DeadlineResponse:
    """생일 날짜 · 마감 시각 저장."""
    return services.funding.update_deadline(member_id, funding_id, body)


@router.post("/{funding_id}/open", response_model=FundingOpenResponse)
def open_funding(
    funding_id: str,
    body: FundingOpenRequest,
    idempotency_key: str | None = Header(default=None),  # 문서화용. 멱등성은 펀딩 상태로 보장함
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> FundingOpenResponse:
    """펀딩 열기."""
    return services.funding.open_funding(member_id, funding_id, body)


@router.get("/{funding_id}/reports", response_model=FundingReportListResponse)
def list_funding_reports(
    funding_id: str, member_id: str = Depends(current_member_id), services: FundingServices = Depends(get_services)
) -> FundingReportListResponse:
    """정정 화면용 신고 목록."""
    return services.correction.list_reports(member_id, funding_id)


@router.post("/{funding_id}/reports/{report_id}/corrections", response_model=CorrectionResponse)
def create_report_correction(
    funding_id: str,
    report_id: str,
    body: CorrectionCreateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> CorrectionResponse:
    """금액 바로잡기 · 확인 안 됨 표시."""
    return services.correction.create_correction(member_id, funding_id, report_id, body)


@router.post("/{funding_id}/manual-deposits", response_model=ManualDepositResponse, status_code=201)
def create_manual_deposit(
    funding_id: str,
    body: ManualDepositCreateRequest,
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> ManualDepositResponse:
    """신고 없이 들어온 입금 더하기."""
    return services.correction.create_manual_deposit(member_id, funding_id, body)


@router.post("/{funding_id}/receipt-confirmation", response_model=ReceiptConfirmationResponse)
def confirm_receipt(
    funding_id: str,
    idempotency_key: str | None = Header(default=None),  # 문서화용. 멱등성은 받았음 시각으로 보장함
    member_id: str = Depends(current_member_id),
    services: FundingServices = Depends(get_services),
) -> ReceiptConfirmationResponse:
    """다 받았어요."""
    return services.correction.confirm_receipt(member_id, funding_id)
