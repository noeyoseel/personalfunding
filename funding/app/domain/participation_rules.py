"""참여 도메인 규칙: 친구 신고 · 합계 · 수정 · 금액 확인 · 추천 금액 · 정정. 입출력 없는 순수 함수임."""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from . import funding_rules
from .model import (
    CLOSED_STATUSES,
    AmountCheck,
    CorrectionKind,
    Funding,
    FundingStatus,
    InvitationView,
    PolicyLimits,
    Report,
    RuleViolation,
)

NICKNAME_MAX_LENGTH = 10  # 친구 신고 · 입금 더하기 별명 길이(API ReportCreateRequest)
CONFIRM_RATIO_DENOMINATOR = 2  # 금액이 목표의 1/2을 넘으면 확인 창(FR-15, 딱 50%는 묻지 않음)
RECOMMEND_FACTORS = ((1, 4), (1, 2), (1, 1))  # 1인 부담 원래 값의 1/4 · 1/2 · 1배(FR-14)
RECOMMEND_ROUND_UNIT = 10_000  # 추천 금액은 1만 원 단위 반올림, 최소도 1만 원(FR-14)
AMOUNT_RATIO_SCALE = Decimal("0.0001")  # 측정 기록 비율 소수 4자리(activity_log.amount NUMERIC(10,4))


def validate_nickname(nickname: str) -> str:
    """별명을 다듬고 1 ~ 10자인지 검사함. 예외: 비었거나 길면 NICKNAME_REQUIRED."""
    cleaned = nickname.strip()
    if not 1 <= len(cleaned) <= NICKNAME_MAX_LENGTH:
        raise RuleViolation("NICKNAME_REQUIRED")
    return cleaned


def ensure_visible_to_friend(funding: Funding | None) -> Funding:
    """친구에게 보여도 되는 펀딩인지 확인함.

    예외: 없음 · 작성 중 · 멈춤 · 정리됨은 구분하지 않고 FUNDING_UNAVAILABLE(NFR-10, 멈춘 사실을 알리지 않음).
    """
    if funding is None or funding.status in (FundingStatus.DRAFT, FundingStatus.PAUSED, FundingStatus.PURGED):
        raise RuleViolation("FUNDING_UNAVAILABLE")
    return funding


def check_reportable(funding: Funding, now: datetime) -> None:
    """신고를 받을 수 있는지 검사함. 진행 중 + 마감 전이 아니면 FUNDING_CLOSED."""
    if funding_rules.effective_status(funding, now) is not FundingStatus.OPEN:
        raise RuleViolation("FUNDING_CLOSED")


def validate_amount_range(amount: int, limits: PolicyLimits) -> None:
    """금액이 1원 이상 · 공통 상한 이하인지 검사함. 목표 금액으로 막지 않음(ADR-017). 예외: INVALID_AMOUNT."""
    if not 1 <= amount <= limits.target_max_amount:
        raise RuleViolation("INVALID_AMOUNT")


def validate_report(nickname: str, amount: int, funding: Funding, limits: PolicyLimits) -> str:
    """새 친구 신고를 검사하고 다듬은 별명을 반환함.

    순서: 별명 → 금액 범위 → 참여 인원 상한.
    예외: NICKNAME_REQUIRED, INVALID_AMOUNT(422), PARTICIPANT_LIMIT(409).
    """
    cleaned = validate_nickname(nickname)
    validate_amount_range(amount, limits)
    if funding.friend_report_count >= limits.participant_limit:
        raise RuleViolation("PARTICIPANT_LIMIT")
    return cleaned


def check_participant_capacity(funding: Funding, limits: PolicyLimits) -> None:
    """친구 신고 수가 인원 상한에 닿았는지 검사함(받을 곳 공개 조건). 예외: 상한 이상이면 PARTICIPANT_LIMIT."""
    if funding.friend_report_count >= limits.participant_limit:
        raise RuleViolation("PARTICIPANT_LIMIT")


def add_to_total(total: int, amount: int) -> int:
    """합계에 금액을 더함."""
    return total + amount


def recalculate_total(total: int, previous_amount: int, new_amount: int) -> int:
    """신고 수정 뒤 합계를 다시 계산함(합계 - 이전 금액 + 새 금액)."""
    return total - previous_amount + new_amount


def is_goal_reached(total: int, target: int) -> bool:
    """합계가 목표 이상이면 목표 도달(UFR-FUND-100)."""
    return total >= target


def is_editable(funding: Funding, now: datetime) -> bool:
    """친구가 자기 신고를 고칠 수 있는지. 진행 중 + 마감 전일 때만 가능."""
    return funding_rules.effective_status(funding, now) is FundingStatus.OPEN


def check_edit_count(report: Report, limits: PolicyLimits) -> None:
    """신고 1건당 수정 횟수 상한을 검사함(ADR-017). 예외: 상한 이상이면 EDIT_LIMIT_REACHED."""
    if report.edit_count >= limits.report_edit_limit:
        raise RuleViolation("EDIT_LIMIT_REACHED")


def _per_person_base(funding: Funding) -> int:
    """추천 금액 · 측정 비율의 기준이 되는 1인 부담 원래 값. 인원이 없으면 평소 선물값, 그것도 없으면 기본 5만 원."""
    if funding.target_amount is not None and funding.expected_friend_count:
        return funding.target_amount // funding.expected_friend_count
    if funding.usual_gift_amount is not None:
        return funding.usual_gift_amount
    return funding_rules.DEFAULT_USUAL_GIFT_AMOUNT


def check_amount(amount: int, funding: Funding, recent_check_count: int, limits: PolicyLimits) -> AmountCheck:
    """확인 창이 필요한지 한 비트로 판단함(ADR-017 목표 역산 방지).

    규칙: 최근 24시간 확인 횟수가 하루 상한을 넘으면 판단 없이 True. 아니면 금액이 목표의 50%를 넘거나
    공통 확인 금액 이상이면 True. 남은 금액(목표 - 합계) 조건은 남은 금액이 드러나므로 넣지 않음.
    """
    if recent_check_count > limits.amount_check_daily_limit:
        return AmountCheck(True)
    target = funding.target_amount or 0
    over_half = amount * CONFIRM_RATIO_DENOMINATOR > target
    return AmountCheck(over_half or amount >= limits.confirm_floor_amount)


def recommend_amounts(funding: Funding, now: datetime) -> list[int]:
    """추천 금액을 계산함(FR-14, AI 아님). 진행 중일 때만 값이 있고 종료면 빈 목록.

    방법: 1인 부담 원래 값의 1/4 · 1/2 · 1배를 1만 원 단위로 반올림하고 최소 1만 원, 목표를 넘으면 목표로 낮춤.
    같은 값은 한 번만 넣음.
    """
    if funding_rules.effective_status(funding, now) is not FundingStatus.OPEN or funding.target_amount is None:
        return []
    base = _per_person_base(funding)
    amounts: list[int] = []
    for numerator, denominator in RECOMMEND_FACTORS:
        raw = base * numerator // denominator
        rounded = (raw + RECOMMEND_ROUND_UNIT // 2) // RECOMMEND_ROUND_UNIT * RECOMMEND_ROUND_UNIT
        amount = min(max(rounded, RECOMMEND_ROUND_UNIT), funding.target_amount)
        if amount not in amounts:
            amounts.append(amount)
    return amounts


def build_invitation_view(funding: Funding, now: datetime) -> InvitationView:
    """친구 화면 계산 값을 만듦. 표시 상태는 OPEN · CLOSED_GOAL · CLOSED_DEADLINE 중 하나임."""
    return InvitationView(
        display_status=funding_rules.effective_status(funding, now),
        recommended_amounts=recommend_amounts(funding, now),
        applied_rule=funding_rules.decide_applied_rule(funding, now),
    )


def check_correctable(funding: Funding, now: datetime, limits: PolicyLimits) -> None:
    """정정할 수 있는지 검사함. 예외: 종료 전 FUNDING_NOT_CLOSED, 기간 끝 · 다 받았어요 뒤 CORRECTION_CLOSED."""
    if funding.status not in CLOSED_STATUSES:
        raise RuleViolation("FUNDING_NOT_CLOSED")
    if not funding_rules.is_correctable(funding, now, limits):
        raise RuleViolation("CORRECTION_CLOSED")


def validate_correction(kind: CorrectionKind, amount: int | None, limits: PolicyLimits) -> None:
    """정정 요청을 검사함. 금액 바로잡기(AMOUNT_FIX)는 금액이 필요하며 1원 이상 · 공통 상한 이하임.

    되돌리기(RESTORE)는 금액을 받지 않음.
    예외: 금액이 없거나 범위 밖이면 INVALID_AMOUNT, 되돌리기에 금액이 있으면 VALIDATION_FAILED.
    """
    if kind is CorrectionKind.AMOUNT_FIX:
        if amount is None:
            raise RuleViolation("INVALID_AMOUNT")
        validate_amount_range(amount, limits)
    elif kind is CorrectionKind.RESTORE and amount is not None:
        raise RuleViolation("VALIDATION_FAILED")


def amount_ratio(amount: int, funding: Funding) -> Decimal:
    """측정 기록용 비율(금액 ÷ 1인 부담 원래 값). 원래 금액은 기록에 남기지 않음(NFR-21)."""
    base = _per_person_base(funding)
    if base <= 0:
        return Decimal(0)
    return (Decimal(amount) / Decimal(base)).quantize(AMOUNT_RATIO_SCALE, rounding=ROUND_HALF_UP)


def goal_ratio(total: int, funding: Funding) -> Decimal:
    """종료 시점의 마지막 모인 비율(합계 ÷ 목표). 측정 기록용이며 소수 4자리임."""
    if not funding.target_amount:
        return Decimal(0)
    return (Decimal(total) / Decimal(funding.target_amount)).quantize(AMOUNT_RATIO_SCALE, rounding=ROUND_HALF_UP)
