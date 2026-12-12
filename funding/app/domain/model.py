"""funding 도메인 모델: 열거형, 엔티티, 값 객체, 계산 결과, 규칙 위반 예외. 표준 라이브러리만 사용함."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum


class FundingStatus(Enum):
    """펀딩 상태. 전이: DRAFT → OPEN → CLOSED_* → PURGED, OPEN ↔ PAUSED."""

    DRAFT = "DRAFT"
    OPEN = "OPEN"
    CLOSED_GOAL = "CLOSED_GOAL"
    CLOSED_DEADLINE = "CLOSED_DEADLINE"
    PAUSED = "PAUSED"
    PURGED = "PURGED"


CLOSED_STATUSES = frozenset({FundingStatus.CLOSED_GOAL, FundingStatus.CLOSED_DEADLINE})
ACTIVE_STATUSES = frozenset({FundingStatus.OPEN, FundingStatus.PAUSED})  # 회원별 "진행 중 1건"에 세는 상태


class FundingGrade(Enum):
    """목표 금액 기준 펀딩 등급(UFR-FUND-090)."""

    NORMAL = "NORMAL"
    HIGH = "HIGH"
    PREMIUM = "PREMIUM"


class ShortfallRule(Enum):
    """모자랄 때 처리 기준. 서비스가 돌려주거나 기부하는 선택지는 없음."""

    OWNER_COVERS = "OWNER_COVERS"
    SWITCH_GIFT = "SWITCH_GIFT"


class SurplusRule(Enum):
    """남을 때 처리 기준."""

    SPEND_ON_GIFT = "SPEND_ON_GIFT"
    OWNER_RETURNS = "OWNER_RETURNS"


class AppliedRule(Enum):
    """종료 뒤 적용되는 처리 기준 한 줄(합계와 목표의 비교 결과)."""

    SHORTFALL = "SHORTFALL"
    SURPLUS = "SURPLUS"
    EXACT = "EXACT"


class FundingItem(Enum):
    """펀딩 열기에 필요한 다섯 가지 항목."""

    GIFT = "GIFT"
    TARGET = "TARGET"
    RECEIVER = "RECEIVER"
    RULES = "RULES"
    DEADLINE = "DEADLINE"


class NextRoute(Enum):
    """로그인 직후 이동할 화면 종류."""

    FUNDING_HOME = "FUNDING_HOME"
    CLOSED_CORRECTION = "CLOSED_CORRECTION"
    GIFT_CREATE = "GIFT_CREATE"


class ReceiverType(Enum):
    """받을 곳 종류."""

    TRANSFER_LINK = "TRANSFER_LINK"
    BANK_ACCOUNT = "BANK_ACCOUNT"


class ReceiverVisibility(Enum):
    """받을 곳 노출 상태. 종료 · 멈춤이면 HIDDEN."""

    VISIBLE = "VISIBLE"
    HIDDEN = "HIDDEN"


class ReportKind(Enum):
    """신고 종류. FRIEND 친구 신고, OWNER_SHARE 주인공 몫, MANUAL 신고 없이 들어온 입금 더하기."""

    FRIEND = "FRIEND"
    OWNER_SHARE = "OWNER_SHARE"
    MANUAL = "MANUAL"


class ReportStatus(Enum):
    """신고 상태. UNCONFIRMED는 합계에서 빠짐."""

    ACTIVE = "ACTIVE"
    UNCONFIRMED = "UNCONFIRMED"


class CorrectionKind(Enum):
    """정정 이력 종류."""

    FRIEND_EDIT = "FRIEND_EDIT"
    AMOUNT_FIX = "AMOUNT_FIX"
    UNCONFIRMED = "UNCONFIRMED"
    RESTORE = "RESTORE"
    MANUAL_ADD = "MANUAL_ADD"


@dataclass(frozen=True)
class Gift:
    """선물 정보 값 객체. 정리됨(PURGED)이면 이름 · 사진 키 · 쇼핑몰 주소를 비우고 가격만 남김(D-14 G3)."""

    name: str | None  # PURGED이면 None
    price: int  # 원 단위
    shop_url: str | None
    photo_key: str | None  # share 사진 키(외래 키 없음)


@dataclass(frozen=True)
class FundingRules:
    """모자랄 때 · 남을 때 처리 기준 값 객체. 둘은 항상 함께 있거나 함께 없음."""

    shortfall_rule: ShortfallRule
    surplus_rule: SurplusRule


@dataclass(frozen=True)
class Funding:
    """펀딩 엔티티. 저장소 기술과 무관한 업무 표현임. 변경은 dataclasses.replace로 새 값을 만듦."""

    funding_id: str
    owner_member_id: str | None  # PURGED이면 None
    occasion: str
    owner_nickname: str | None  # PURGED이면 None
    status: FundingStatus
    gift: Gift | None
    target_amount: int | None
    expected_friend_count: int | None
    usual_gift_amount: int | None
    rules: FundingRules | None
    birthday: date | None
    deadline_at: datetime | None
    invite_token: str | None
    grade: FundingGrade | None
    total_reported: int  # ACTIVE 신고 합계(원). 신고와 같은 트랜잭션에서만 갱신함
    friend_report_count: int  # ACTIVE 친구 신고 수
    created_at: datetime
    updated_at: datetime  # 작성 중 마지막 수정 시각(만들기 · 작성 중 저장 · 열기). 작성 중 보관 기간의 기준(D-14 G1)
    opened_at: datetime | None
    closed_at: datetime | None
    receipt_confirmed_at: datetime | None
    paused_at: datetime | None
    status_reason: str | None


@dataclass(frozen=True)
class Report:
    """보냈어요 신고 엔티티.

    펀딩이 정리(PURGED)되면 DB의 별명은 NULL이 되지만(D-14 G3) 정리된 펀딩의 신고는 도메인으로 읽지 않음.
    """

    report_id: str
    funding_id: str
    nickname: str
    amount: int
    original_amount: int | None  # 주인공이 바로잡기 전 금액
    kind: ReportKind
    status: ReportStatus
    reported_at: datetime
    corrected_at: datetime | None
    edit_count: int  # 친구가 종료 전에 고친 횟수
    first_amount: int | None  # 친구 신고의 처음 금액. DDL 0001 유지용이며 친구용 % 계산에는 쓰지 않음(D-04)


@dataclass(frozen=True)
class CorrectionRecord:
    """정정 이력 한 줄. 추가 전용이라 수정 · 삭제하지 않음."""

    report_id: str
    kind: CorrectionKind
    previous_amount: int | None
    new_amount: int | None
    recorded_at: datetime


@dataclass(frozen=True)
class ReportTotals:
    """신고 집계 결과. ACTIVE 신고만 센다."""

    friend_total: int
    owner_share: int
    manual_total: int
    friend_count: int

    def total(self) -> int:
        """친구 신고 + 주인공 몫 + 입금 더하기의 합계를 반환함."""
        return self.friend_total + self.owner_share + self.manual_total


@dataclass(frozen=True)
class Receiver:
    """받을 곳 엔티티. 평문 없이 암호문과 가림값만 가짐."""

    funding_id: str
    receiver_type: ReceiverType
    cipher_text: str
    masked_value: str  # 링크 "연결됨", 계좌 은행 이름 + 끝 4자리
    visibility: ReceiverVisibility
    delete_due_at: datetime | None


@dataclass(frozen=True)
class ReceiverSecret:
    """받을 곳 평문. 저장소로 들어가지 않고 암호화 포트로만 전달함."""

    receiver_type: ReceiverType
    transfer_link: str | None
    bank_code: str | None
    account_number: str | None
    holder_name: str | None


@dataclass(frozen=True)
class ReceiverSummary:
    """주인공 화면용 받을 곳 요약(복호화 없음)."""

    receiver_type: ReceiverType
    masked_value: str


@dataclass(frozen=True)
class OwnerFundingStats:
    """회원의 펀딩 현황. 개설 한도 판단에 씀."""

    active_count: int  # OPEN · PAUSED 건수
    last_birthday_opened_at: datetime | None
    draft: Funding | None


@dataclass(frozen=True)
class PolicyLimits:
    """운영 설정값 14개. 설정 저장소에서 읽으며 코드에 값을 두지 않음."""

    target_min_amount: int
    target_max_amount: int  # 목표 상한이자 친구 한 사람 금액의 공통 상한(ADR-017)
    active_funding_limit: int
    birthday_interval_days: int
    birthday_max_days: int
    participant_limit: int
    correction_days: int
    receiver_delete_days: int
    report_retention_days: int
    draft_retention_days: int  # 작성 중 펀딩을 마지막 수정 뒤 지우기까지의 일수(D-14 G1)
    job_batch_size: int
    confirm_floor_amount: int
    amount_check_daily_limit: int
    report_edit_limit: int


@dataclass(frozen=True)
class LinkSettings:
    """초대 링크 · 사진 주소 접두."""

    invite_base_url: str
    photo_base_url: str


@dataclass(frozen=True)
class BurdenEstimate:
    """1인당 예상 부담액 계산 결과."""

    target_amount: int
    friend_count: int
    per_person_raw: int  # 원 단위 내림
    per_person: int  # 천 원 단위 반올림 표시값
    over_usual_gift: bool


@dataclass(frozen=True)
class AmountCheck:
    """보탤 금액 확인 결과. 한 비트뿐이며 목표 · 합계 정보를 담지 않음(ADR-017)."""

    needs_confirm: bool


@dataclass(frozen=True)
class OwnerView:
    """주인공 화면 계산 값."""

    progress_percent: int
    per_person_amount: int | None
    missing_items: list[FundingItem]
    applied_rule: AppliedRule | None
    correction_until: datetime | None
    correctable: bool


@dataclass(frozen=True)
class InvitationView:
    """친구 화면 계산 값. 모인 %를 담지 않음(FR-27 미승인, D-04)."""

    display_status: FundingStatus
    recommended_amounts: list[int]
    applied_rule: AppliedRule | None


@dataclass(frozen=True)
class PublicSummary:
    """share 전용 공개 요약. 목표 금액 · 선물 가격 · 받을 곳 없음."""

    funding_id: str
    owner_member_id: str | None
    invite_token: str | None
    gift_name: str | None
    photo_key: str | None
    status: FundingStatus
    applied_rule_value: str | None


@dataclass(frozen=True)
class PhotoKeyState:
    """사진 키 한 개의 참조 상태."""

    photo_key: str
    referenced: bool
    funding_ids: list[str]
    funding_status: FundingStatus | None
    deleted: bool


@dataclass(frozen=True)
class FundingExistence:
    """펀딩 ID 한 개의 존재 여부(X-01)."""

    funding_id: str
    exists: bool
    status: FundingStatus | None


class RuleViolation(Exception):
    """도메인 규칙 위반. code는 API 오류 코드 값이며 HTTP 상태는 application이 정함."""

    def __init__(self, code: str, missing_fields: list[FundingItem] | None = None):
        super().__init__(code)
        self.code = code
        self.missing_fields = missing_fields
