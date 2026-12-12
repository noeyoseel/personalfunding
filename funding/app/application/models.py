"""funding 서비스 요청 · 응답 · 오류 모델(DTO)과 공통 규약.

친구용 Invitation* 모델에는 목표 금액 · 선물 가격 · 1인당 예상 부담액 · 개별 신고 금액 · 모인 % ·
다른 친구 이름 필드를 두지 않음(NFR-10, ADR-017, D-04). 주인공용 Funding* 모델과 분리함.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator
from pydantic.alias_generators import to_camel

from app.domain.model import (
    AppliedRule,
    FundingGrade,
    FundingItem,
    FundingStatus,
    NextRoute,
    ReceiverType,
    ReportKind,
    ReportStatus,
    RuleViolation,
    ShortfallRule,
    SurplusRule,
)

# API 오류 코드 → HTTP 상태. 429 TOO_MANY_REQUESTS는 Gateway가 응답하므로 서비스는 쓰지 않음
STATUS_BY_CODE: dict[str, int] = {
    "UNAUTHORIZED": 401,
    "INTERNAL_TOKEN_INVALID": 401,
    "EDIT_TOKEN_MISMATCH": 403,
    "FUNDING_NOT_FOUND": 404,
    "FUNDING_UNAVAILABLE": 404,
    "REPORT_NOT_FOUND": 404,
    "ACTIVE_FUNDING_EXISTS": 409,
    "YEARLY_LIMIT": 409,
    "FUNDING_ALREADY_OPEN": 409,
    "FUNDING_CLOSED": 409,
    "FUNDING_NOT_CLOSED": 409,
    "FUNDING_NOT_OPEN": 409,
    "FUNDING_NOT_PAUSED": 409,
    "DEADLINE_PASSED": 409,
    "CORRECTION_CLOSED": 409,
    "PARTICIPANT_LIMIT": 409,
    "EDIT_LIMIT_REACHED": 409,
    "VALIDATION_FAILED": 422,
    "TARGET_OUT_OF_RANGE": 422,
    "GIFT_SOURCE_REQUIRED": 422,
    "INVALID_LINK": 422,
    "UNSUPPORTED_LINK_HOST": 422,
    "SELF_CHECK_REQUIRED": 422,
    "INVALID_ACCOUNT": 422,
    "BIRTHDAY_PASSED": 422,
    "BIRTHDAY_TOO_FAR": 422,
    "DEADLINE_IN_PAST": 422,
    "DEADLINE_AFTER_BIRTHDAY": 422,
    "MISSING_ITEMS": 422,
    "RULE_ACK_REQUIRED": 422,
    "OWNER_SHARE_TOO_LARGE": 422,
    "NICKNAME_REQUIRED": 422,
    "INVALID_AMOUNT": 422,
    "SAVE_FAILED": 503,
}

# 개발 확인용 메시지. 웹 앱은 code로 안내 문구를 고르며 message는 화면에 그대로 쓰지 않음
MESSAGE_BY_CODE: dict[str, str] = {
    "UNAUTHORIZED": "로그인이 필요해요",
    "INTERNAL_TOKEN_INVALID": "내부 호출 토큰이 올바르지 않음",
    "EDIT_TOKEN_MISMATCH": "이 신고를 고칠 수 없어요",
    "FUNDING_NOT_FOUND": "펀딩을 찾을 수 없어요",
    "FUNDING_UNAVAILABLE": "지금은 볼 수 없는 펀딩이에요",
    "REPORT_NOT_FOUND": "신고를 찾을 수 없어요",
    "ACTIVE_FUNDING_EXISTS": "이미 진행 중인 펀딩이 있어요",
    "YEARLY_LIMIT": "펀딩은 1년에 한 번 열 수 있어요",
    "FUNDING_ALREADY_OPEN": "연 뒤에는 고칠 수 없어요",
    "FUNDING_CLOSED": "이미 다 모였거나 마감된 펀딩이에요",
    "FUNDING_NOT_CLOSED": "아직 끝나지 않은 펀딩이에요",
    "FUNDING_NOT_OPEN": "진행 중인 펀딩에서만 할 수 있어요",
    "FUNDING_NOT_PAUSED": "멈춘 펀딩에서만 할 수 있어요",
    "DEADLINE_PASSED": "마감 시각이 이미 지났어요",
    "CORRECTION_CLOSED": "정정할 수 있는 기간이 끝났어요",
    "PARTICIPANT_LIMIT": "참여 인원이 다 찼어요",
    "EDIT_LIMIT_REACHED": "더 고칠 수 없어요. 주인공에게 알려 주세요",
    "VALIDATION_FAILED": "입력 형식을 확인해 주세요",
    "TARGET_OUT_OF_RANGE": "목표 금액은 정해진 범위 안에서 정해 주세요",
    "GIFT_SOURCE_REQUIRED": "사진이나 쇼핑몰 주소 중 하나는 꼭 넣어 주세요",
    "INVALID_LINK": "송금 링크를 다시 확인해 주세요",
    "UNSUPPORTED_LINK_HOST": "카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요",
    "SELF_CHECK_REQUIRED": "내 링크가 맞는지 확인해 주세요",
    "INVALID_ACCOUNT": "계좌 정보를 다시 확인해 주세요",
    "BIRTHDAY_PASSED": "생일이 이미 지났어요",
    "BIRTHDAY_TOO_FAR": "생일이 너무 멀어요",
    "DEADLINE_IN_PAST": "마감 시각은 지금 뒤로 정해 주세요",
    "DEADLINE_AFTER_BIRTHDAY": "마감 시각은 생일 전으로 정해 주세요",
    "MISSING_ITEMS": "펀딩을 열려면 빠진 항목을 채워 주세요",
    "RULE_ACK_REQUIRED": "처리 기준 확인에 체크해 주세요",
    "OWNER_SHARE_TOO_LARGE": "주인공 몫이 너무 커요",
    "NICKNAME_REQUIRED": "별명을 1자 이상 10자 이하로 적어 주세요",
    "INVALID_AMOUNT": "금액을 다시 확인해 주세요",
    "SAVE_FAILED": "저장되지 않았어요. 다시 눌러 주세요",
}


class FundingError(Exception):
    """계층 공통 오류. 코드 · 메시지 · HTTP 상태를 함께 담으며 presentation이 오류 응답으로 바꿈."""

    def __init__(
        self,
        code: str,
        message: str | None = None,
        status_code: int | None = None,
        missing_fields: list[FundingItem] | None = None,
    ):
        text = message if message is not None else MESSAGE_BY_CODE.get(code, code)
        super().__init__(text)
        self.code = code
        self.message = text
        self.status_code = status_code if status_code is not None else STATUS_BY_CODE.get(code, 400)
        self.missing_fields = missing_fields

    @classmethod
    def from_violation(cls, violation: RuleViolation) -> "FundingError":
        """도메인 규칙 위반을 계층 공통 오류로 바꿈(HTTP 상태는 STATUS_BY_CODE가 정함)."""
        return cls(violation.code, missing_fields=violation.missing_fields)


class CamelModel(BaseModel):
    """API 명세의 camelCase 속성명과 Python snake_case 필드를 연결하는 공통 기반 모델."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ApiConfig(BaseModel):
    """API 진입점 설정. bootstrap이 환경변수에서 읽어 presentation에 전달함."""

    cors_allowed_origins: list[str] = Field(default_factory=list)  # 허용 Origin 목록, 비어 있으면 CORS 미허용
    log_level: str = "INFO"


class ErrorResponse(CamelModel):
    """오류 응답 본문. API 명세 공통 오류 스키마와 필드를 맞춤."""

    code: str
    message: str
    missing_fields: list[FundingItem] | None = Field(default=None, description="MISSING_ITEMS일 때 채워야 할 항목")


class EventName:
    """측정 기록 이벤트 이름. 개인정보 없는 코드 값만 씀(NFR-21)."""

    DRAFT_CREATED = "FUNDING_DRAFT_CREATED"  # D-06: 선물 올리기 이탈 계산의 시작점
    GIFT_SAVED = "GIFT_SAVED"
    BURDEN_ESTIMATED = "BURDEN_ESTIMATED"
    TARGET_SAVED = "TARGET_SAVED"
    RULES_SAVED = "RULES_SAVED"
    DEADLINE_SAVED = "DEADLINE_SAVED"
    RECEIVER_SAVED = "RECEIVER_SAVED"
    FUNDING_OPENED = "FUNDING_OPENED"
    FUNDING_CLOSED = "FUNDING_CLOSED"
    FUNDING_PAUSED = "FUNDING_PAUSED"
    FUNDING_RESUMED = "FUNDING_RESUMED"
    FUNDING_PURGED = "FUNDING_PURGED"
    DRAFTS_EXPIRED_DELETED = "DRAFTS_EXPIRED_DELETED"  # D-14 G1: 펀딩 ID 없이 건수만 남김
    RECEIPT_CONFIRMED = "RECEIPT_CONFIRMED"
    RECEIVER_PURGED = "RECEIVER_PURGED"
    MEMBER_FUNDINGS_DELETED = "MEMBER_FUNDINGS_DELETED"
    INVITATION_VIEWED = "INVITATION_VIEWED"
    AMOUNT_CHECKED = "AMOUNT_CHECKED"
    RECEIVER_REVEALED = "RECEIVER_REVEALED"
    REPORT_CREATED = "REPORT_CREATED"
    REPORT_EDITED = "REPORT_EDITED"
    CORRECTION_APPLIED = "CORRECTION_APPLIED"
    MANUAL_DEPOSIT_ADDED = "MANUAL_DEPOSIT_ADDED"


@dataclass(frozen=True)
class ActivityLogEntry:
    """측정 기록 한 줄. 이름 · 연락처 · 계좌번호 · 송금 링크 · 토큰 값과 원래 금액을 담지 않음."""

    event_name: str
    occurred_at: datetime
    funding_id: str | None = None
    step: str | None = None
    choice: str | None = None
    amount: Decimal | None = None  # 원래 금액이 아니라 비율


def _check_uuid(value: str) -> str:
    """UUID 형식이면 소문자 표준형으로 돌려주고, 아니면 ValueError를 올려 입력 검증 실패로 처리하게 함."""
    return str(uuid.UUID(value))


# ---------- 공통 조각 ----------
class RulesSummary(CamelModel):
    """처리 기준 요약(친구 · 주인공 공통, 금액 없음)."""

    shortfall_rule: ShortfallRule
    surplus_rule: SurplusRule
    applied_rule: AppliedRule | None = None


# ---------- 주인공: 만들기 · 선물 · 목표 ----------
class FundingCreateRequest(CamelModel):
    """펀딩 초안 만들기 요청(POST /api/v1/fundings)."""

    occasion: Literal["BIRTHDAY"] = Field(description="계기. v0.1은 BIRTHDAY만")
    owner_nickname: str = Field(min_length=1, max_length=20, description="친구 화면에 보일 주인공 별명")


class FundingCreateResponse(CamelModel):
    """펀딩 초안 만들기 응답."""

    funding_id: str
    status: FundingStatus


class GiftUpdateRequest(CamelModel):
    """선물 정보 저장 요청. 사진 키 · 쇼핑몰 주소 중 하나 이상은 도메인 규칙이 검사함."""

    name: str = Field(min_length=1, max_length=40)
    price: StrictInt = Field(ge=1)
    shop_url: str | None = Field(default=None, max_length=2048)
    photo_key: str | None = Field(default=None, max_length=255, description="share 사진 올리기로 받은 키")


class GiftResponse(CamelModel):
    """선물 정보 저장 응답."""

    name: str
    price: int
    shop_url: str | None
    photo_key: str | None
    photo_url: str | None
    default_target_amount: int = Field(description="목표 금액 기본값(= 선물 가격)")


class BurdenEstimateResponse(CamelModel):
    """1인당 예상 부담액 응답(주인공 전용)."""

    target_amount: int
    friend_count: int
    per_person_amount_raw: int
    per_person_amount: int
    guide_code: Literal["OVER_USUAL_GIFT"] | None = None


class TargetUpdateRequest(CamelModel):
    """목표 금액 저장 요청. 범위는 도메인 규칙이 설정값으로 검사함."""

    target_amount: StrictInt = Field(ge=1)
    expected_friend_count: StrictInt | None = Field(default=None, ge=1, le=50)


class TargetResponse(CamelModel):
    """목표 금액 저장 응답."""

    target_amount: int
    expected_friend_count: int | None
    min_amount: int
    max_amount: int


# ---------- 주인공: 받을 곳 · 기준 · 마감 ----------
class ReceiverUpdateRequest(CamelModel):
    """받을 곳 저장 요청. 종류별 형식 검사는 도메인 규칙이 오류 코드로 구분해 돌려줌."""

    type: ReceiverType
    transfer_link: str | None = Field(default=None, max_length=2048)
    owner_confirmed: StrictBool | None = None
    bank_code: str | None = Field(default=None, max_length=10)
    account_number: str | None = Field(default=None, max_length=40)
    holder_name: str | None = Field(default=None, max_length=40)


class ReceiverSummaryResponse(CamelModel):
    """받을 곳 가림값(평문 없음)."""

    type: ReceiverType
    masked_value: str


class RulesUpdateRequest(CamelModel):
    """처리 기준 저장 요청. 두 값 모두 필수이며 미리 골라진 값이 없음."""

    shortfall_rule: ShortfallRule
    surplus_rule: SurplusRule


class RulesResponse(CamelModel):
    """처리 기준 저장 응답."""

    shortfall_rule: ShortfallRule
    surplus_rule: SurplusRule


class DeadlineUpdateRequest(CamelModel):
    """생일 날짜 · 마감 시각 저장 요청. 마감 시각은 시간대가 붙은 값만 받음."""

    birthday: date
    deadline_at: AwareDatetime


class DeadlineResponse(CamelModel):
    """생일 날짜 · 마감 시각 저장 응답."""

    birthday: date
    deadline_at: datetime


# ---------- 주인공: 열기 · 조회 ----------
class FundingOpenRequest(CamelModel):
    """펀딩 열기 요청. rule_acknowledged가 true가 아니면 도메인 규칙이 RULE_ACK_REQUIRED로 막음."""

    rule_acknowledged: StrictBool


class FundingOpenResponse(CamelModel):
    """펀딩 열기 응답. 이미 열린 펀딩을 다시 열면 기존 결과를 그대로 돌려줌."""

    funding_id: str
    status: FundingStatus
    invite_token: str
    invite_url: str
    grade: FundingGrade
    opened_at: datetime


class OwnerGift(CamelModel):
    """주인공용 선물 정보(가격 포함)."""

    name: str | None
    price: int | None
    shop_url: str | None
    photo_key: str | None
    photo_url: str | None


class FundingOwnerResponse(CamelModel):
    """주인공용 펀딩 화면 값. 작성 중이면 아직 정하지 않은 항목은 null임."""

    funding_id: str
    status: FundingStatus
    gift: OwnerGift | None
    target_amount: int | None
    expected_friend_count: int | None
    per_person_amount: int | None
    total_reported: int
    progress_percent: int
    owner_contribution: int | None
    cheer_count: int
    cheerer_nicknames: list[str]
    rules: RulesSummary | None
    birthday: date | None
    deadline_at: datetime | None
    grade: FundingGrade | None
    invite_url: str | None
    receiver: ReceiverSummaryResponse | None
    missing_items: list[FundingItem]
    closed_at: datetime | None
    correction_until: datetime | None
    correctable: bool
    receipt_confirmed_at: datetime | None


# ---------- 주인공: 정정 · 다 받았어요 ----------
class ReportItem(CamelModel):
    """정정 화면 신고 한 줄(주인공 전용, 개별 금액 포함)."""

    report_id: str
    nickname: str
    amount: int
    original_amount: int | None
    kind: ReportKind
    status: ReportStatus
    reported_at: datetime
    corrected_at: datetime | None


class FundingReportListResponse(CamelModel):
    """정정 화면 응답."""

    items: list[ReportItem]
    total_reported: int
    target_amount: int
    progress_percent: int
    unconfirmed_count: int
    correctable: bool
    correction_until: datetime | None
    rules: RulesSummary


class CorrectionCreateRequest(CamelModel):
    """금액 바로잡기 · 확인 안 됨 표시 · 되돌리기 요청. 금액 바로잡기만 amount가 필요하고 되돌리기는 받지 않음."""

    type: Literal["AMOUNT_FIX", "UNCONFIRMED", "RESTORE"]
    amount: StrictInt | None = None


class CorrectionResponse(CamelModel):
    """정정 결과."""

    report: ReportItem
    total_reported: int
    progress_percent: int
    rules: RulesSummary


class ManualDepositCreateRequest(CamelModel):
    """신고 없이 들어온 입금 더하기 요청. 별명 · 금액 범위는 도메인 규칙이 오류 코드로 구분함."""

    nickname: str
    amount: StrictInt


class ManualDepositResponse(CamelModel):
    """입금 더하기 결과."""

    report_id: str
    kind: ReportKind
    total_reported: int
    progress_percent: int
    rules: RulesSummary


class ReceiptConfirmationResponse(CamelModel):
    """다 받았어요 결과."""

    receipt_confirmed_at: datetime
    receiver_deleted: bool
    rules: RulesSummary
    survey_link_code: str | None = None


# ---------- 친구용 ----------
class InvitationGift(CamelModel):
    """친구용 선물 정보(가격 없음)."""

    name: str
    photo_url: str | None
    shop_url: str | None


class InvitationSummaryResponse(CamelModel):
    """친구용 초대 요약. 모인 % · 목표 · 가격 · 부담액 · 개별 금액 · 다른 친구 이름 필드가 없음."""

    status: Literal["OPEN", "CLOSED_GOAL", "CLOSED_DEADLINE"]
    owner_nickname: str
    gift: InvitationGift
    cheer_count: int
    rules: RulesSummary
    deadline_at: datetime
    recommended_amounts: list[int]


class AmountCheckRequest(CamelModel):
    """보탤 금액 확인 요청. 금액 범위는 도메인 규칙이 INVALID_AMOUNT로 구분함."""

    amount: StrictInt
    method: Literal["RECOMMENDED_1", "RECOMMENDED_2", "RECOMMENDED_3", "CUSTOM"]


class AmountCheckResponse(CamelModel):
    """보탤 금액 확인 응답. 확인 필요 한 비트만 담음(ADR-017)."""

    needs_confirm: bool


class InvitationReceiverResponse(CamelModel):
    """받을 곳 평문 1개. 링크면 transfer_link만, 계좌면 은행 · 계좌번호 · 예금주만 채움."""

    type: ReceiverType
    transfer_link: str | None = None
    bank_code: str | None = None
    bank_name: str | None = None
    account_number: str | None = None
    holder_name: str | None = None
    holder_name_notice_code: Literal["OWNER_ENTERED_NAME"] | None = None
    guide_code: Literal["CHECK_BEFORE_TRANSFER"] | None = "CHECK_BEFORE_TRANSFER"


class ReportCreateRequest(CamelModel):
    """보냈어요 신고 요청. 별명 · 금액만 받으며 연락처 등 다른 항목은 없음(NFR-11)."""

    report_id: str = Field(description="웹 앱이 만든 신고 ID(UUID). 재시도 때 같은 값")
    nickname: str
    amount: StrictInt

    @field_validator("report_id")
    @classmethod
    def _report_id_is_uuid(cls, value: str) -> str:
        """신고 ID가 UUID 형식인지 확인하고 표준형으로 바꿈."""
        return _check_uuid(value)


class ReportCreateResponse(CamelModel):
    """보냈어요 신고 응답. 모인 %는 넣지 않고 목표 도달 여부만 closed로 알림."""

    report_id: str
    edit_token: str
    cheer_count: int
    closed: bool


class MyReportResponse(CamelModel):
    """내 신고(수정 토큰 일치 시). 다른 친구 정보 없음."""

    report_id: str
    nickname: str
    amount: int
    editable: bool


class ReportUpdateRequest(CamelModel):
    """내 신고 수정 요청."""

    nickname: str
    amount: StrictInt


class ReportUpdateResponse(CamelModel):
    """내 신고 수정 응답."""

    report_id: str
    closed: bool


class InvitationEventRequest(CamelModel):
    """친구 화면 이벤트 기록 요청. 허용 목록 이벤트만 받음."""

    event: Literal["ABUSE_CONTACT_OPENED"]


class MyFundingItem(CamelModel):
    """내 펀딩 기록 카드 1장(D-09). 주인공 본인 화면이지만 목록에는 금액 필드를 두지 않음."""

    funding_id: str
    status: FundingStatus
    gift_name: str | None
    deadline_at: datetime | None
    closed_at: datetime | None
    receipt_confirmed_at: datetime | None


class MyFundingListResponse(CamelModel):
    """내 펀딩 기록 목록(D-09). 최근 만든 순, 페이지 나눔 없음(1년 1회 열기 + 보관 기간 정리로 건수가 적음)."""

    items: list[MyFundingItem]


# ---------- 내부 ----------
class ActiveFundingResponse(CamelModel):
    """로그인 직후 이동 대상(S1-a)."""

    funding_id: str | None
    status: FundingStatus | None
    next_route: NextRoute


class PublicSummaryResponse(CamelModel):
    """share 전용 공개 요약(S2). 목표 · 가격 · 개별 금액 · 받을 곳 없음."""

    funding_id: str
    owner_member_id: str | None
    invite_token: str | None
    gift_name: str | None
    photo_key: str | None
    status: FundingStatus
    applied_rule: Literal["OWNER_COVERS", "SWITCH_GIFT", "SPEND_ON_GIFT", "OWNER_RETURNS"] | None


class PhotoKeyStatusRequest(CamelModel):
    """사진 키 · 펀딩 존재 일괄 조회 요청(각 500개 이하, 둘 다 비면 서비스가 VALIDATION_FAILED로 막음)."""

    photo_keys: list[str] = Field(max_length=500)
    funding_ids: list[str] | None = Field(default=None, max_length=500)


class PhotoKeyStatusItem(CamelModel):
    """사진 키별 참조 상태."""

    photo_key: str
    referenced: bool
    funding_ids: list[str]
    funding_status: FundingStatus | None
    deleted: bool | None


class FundingExistenceItem(CamelModel):
    """펀딩별 존재 여부."""

    funding_id: str
    exists: bool
    status: FundingStatus | None


class PhotoKeyStatusResponse(CamelModel):
    """사진 키 · 펀딩 존재 일괄 조회 응답."""

    items: list[PhotoKeyStatusItem]
    fundings: list[FundingExistenceItem]


class MemberDeletionRequest(CamelModel):
    """탈퇴 회원 펀딩 삭제 요청(S1-b)."""

    member_id: str

    @field_validator("member_id")
    @classmethod
    def _member_id_is_uuid(cls, value: str) -> str:
        """회원 ID가 UUID 형식인지 확인함."""
        return _check_uuid(value)


class MemberDeletionResponse(CamelModel):
    """탈퇴 삭제 결과."""

    deleted_funding_ids: list[str]
    deleted_count: int


class FundingStatusChangeRequest(CamelModel):
    """멈춤 · 되돌리기 요청(운영자 내부 절차)."""

    reason_code: Literal[
        "IMPERSONATION_SUSPECTED", "FRAUD_REPORTED", "OWNER_INQUIRY_RESOLVED", "MISTAKEN_PAUSE", "OTHER"
    ]
    memo: str | None = Field(default=None, max_length=200, description="운영 메모. 개인정보를 쓰지 않음")


class FundingStatusChangeResponse(CamelModel):
    """멈춤 · 되돌리기 결과."""

    funding_id: str
    status: FundingStatus
    changed_at: datetime


class CloseExpiredJobResponse(CamelModel):
    """마감 일괄 종료 결과."""

    closed_count: int


class PurgeReceiversJobResponse(CamelModel):
    """받을 곳 기한 삭제 결과."""

    deleted_count: int


class PurgeExpiredJobResponse(CamelModel):
    """보관 기간 정리 결과. 작성 중 펀딩 삭제 건수는 D-14 G1로 추가한 칸(기존 purgedCount는 그대로)."""

    purged_count: int
    deleted_draft_count: int = 0
