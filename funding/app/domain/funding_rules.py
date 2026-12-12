"""funding 도메인 규칙: 상태 · 선물 · 목표 · 마감 · 개설 한도 · 주인공 화면 값 · 공개 요약. 입출력 없는 순수 함수임."""

import uuid
from datetime import date, datetime, timedelta, timezone

from .model import (
    ACTIVE_STATUSES,
    CLOSED_STATUSES,
    AppliedRule,
    BurdenEstimate,
    Funding,
    FundingExistence,
    FundingGrade,
    FundingItem,
    FundingStatus,
    Gift,
    NextRoute,
    OwnerFundingStats,
    OwnerView,
    PhotoKeyState,
    PolicyLimits,
    PublicSummary,
    RuleViolation,
)

KST = timezone(timedelta(hours=9))  # 한국 표준시. 서머타임이 없어 고정 오프셋으로 충분함

# 아래 상수는 요구사항이 값을 고정한 계산 규칙이며 운영 중 바꾸는 정책값이 아님(정책값 14개는 PolicyLimits)
DEFAULT_USUAL_GIFT_AMOUNT = 50_000  # 평소 선물값 입력이 없을 때의 기준(API 명세 burden-estimate, UFR-FUND-030)
DISPLAY_ROUND_UNIT = 1_000  # 1인당 예상 부담액 표시값은 천 원 단위 반올림(UFR-FUND-030)
HIGH_GRADE_FLOOR = 150_000  # 고액 등급 시작 금액(UFR-FUND-090)
PREMIUM_GRADE_EXCLUSIVE_FLOOR = 300_000  # 이 금액을 넘으면 프리미엄 등급(UFR-FUND-090)
GIFT_NAME_MAX_LENGTH = 40  # 선물 이름 길이(API GiftUpdateRequest)
SHOP_URL_MAX_LENGTH = 2048  # 쇼핑몰 주소 길이(API GiftUpdateRequest)


def new_funding_id() -> str:
    """펀딩 ID를 만듦. 펀딩 식별자는 이 함수에서만 생성함."""
    return str(uuid.uuid4())


def new_report_id() -> str:
    """서버가 만드는 신고 ID(입금 더하기 · 주인공 몫)를 만듦. 친구 신고 ID는 웹 앱이 만든 값을 씀."""
    return str(uuid.uuid4())


def is_valid_uuid(value: str | None) -> bool:
    """문자열이 UUID 형식인지 판단함. 잘못된 ID가 저장소 오류로 번지지 않게 먼저 거름."""
    if not value:
        return False
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def ensure_owner(funding: Funding | None, member_id: str) -> Funding:
    """주인공 본인의 펀딩인지 확인함.

    예외: 없음 · 남의 펀딩 · 정리됨(PURGED)이면 FUNDING_NOT_FOUND. 남의 펀딩의 존재를 알리지 않기 위해 구분하지 않음.
    """
    if funding is None or funding.status is FundingStatus.PURGED or funding.owner_member_id != member_id:
        raise RuleViolation("FUNDING_NOT_FOUND")
    return funding


def ensure_draft(funding: Funding) -> None:
    """작성 중(DRAFT)인지 확인함. 연 뒤에는 선물 · 목표 · 받을 곳 · 기준 · 마감을 고칠 수 없음.

    예외: DRAFT가 아니면 FUNDING_ALREADY_OPEN.
    """
    if funding.status is not FundingStatus.DRAFT:
        raise RuleViolation("FUNDING_ALREADY_OPEN")


def _is_http_url(value: str) -> bool:
    """http · https 주소 형식인지 판단함(공백 없음, 호스트 있음)."""
    from urllib.parse import urlparse

    if any(ch.isspace() for ch in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def validate_gift(gift: Gift) -> Gift:
    """선물 정보를 검사하고 정리한 값을 반환함.

    규칙: 이름 1 ~ 40자, 가격 1원 이상, 쇼핑몰 주소는 http(s) 형식, 사진 키 · 쇼핑몰 주소 중 하나 이상(UFR-FUND-010).
    예외: 형식 위반 VALIDATION_FAILED, 사진 키 · 주소 모두 없음 GIFT_SOURCE_REQUIRED.
    """
    name = (gift.name or "").strip()
    if not 1 <= len(name) <= GIFT_NAME_MAX_LENGTH or gift.price < 1:
        raise RuleViolation("VALIDATION_FAILED")
    shop_url = (gift.shop_url or "").strip() or None
    photo_key = (gift.photo_key or "").strip() or None
    if shop_url is not None and (len(shop_url) > SHOP_URL_MAX_LENGTH or not _is_http_url(shop_url)):
        raise RuleViolation("VALIDATION_FAILED")
    if shop_url is None and photo_key is None:
        raise RuleViolation("GIFT_SOURCE_REQUIRED")
    return Gift(name=name, price=gift.price, shop_url=shop_url, photo_key=photo_key)


def default_target_amount(price: int) -> int:
    """목표 금액 기본값. 선물 가격과 같음(UFR-FUND-020)."""
    return price


def validate_target(target_amount: int, limits: PolicyLimits) -> int:
    """목표 금액이 최소 ~ 시범 상한 범위인지 검사함. 예외: 범위 밖이면 TARGET_OUT_OF_RANGE."""
    if not limits.target_min_amount <= target_amount <= limits.target_max_amount:
        raise RuleViolation("TARGET_OUT_OF_RANGE")
    return target_amount


def _round_to_unit(value: int, unit: int) -> int:
    """정수를 unit 단위로 반올림함(절반은 올림)."""
    return (value + unit // 2) // unit * unit


def estimate_burden(target_amount: int, friend_count: int, usual_gift_amount: int | None) -> BurdenEstimate:
    """1인당 예상 부담액을 계산함. 정해진 계산 규칙이며 AI가 아님(PRD WN-07).

    방법: 원래 값은 목표 ÷ 인원(원 단위 내림), 표시값은 천 원 단위 반올림. 원래 값이 평소 선물값
    (입력이 없으면 5만 원)보다 크면 안내만 함(막지 않음).
    """
    raw = target_amount // friend_count
    usual = usual_gift_amount if usual_gift_amount is not None else DEFAULT_USUAL_GIFT_AMOUNT
    return BurdenEstimate(
        target_amount=target_amount,
        friend_count=friend_count,
        per_person_raw=raw,
        per_person=_round_to_unit(raw, DISPLAY_ROUND_UNIT),
        over_usual_gift=raw > usual,
    )


def validate_deadline(birthday: date, deadline_at: datetime, now: datetime, limits: PolicyLimits) -> None:
    """생일 날짜와 마감 시각을 검사함(UFR-FUND-060). 날짜 기준은 한국 시간임.

    규칙: 생일은 오늘 이후 ~ birthday_max_days일째까지. 마감은 지금보다 뒤이고 생일 00:00(한국 시간)보다 앞.
    예외: BIRTHDAY_PASSED, BIRTHDAY_TOO_FAR, DEADLINE_IN_PAST, DEADLINE_AFTER_BIRTHDAY(이 순서로 검사).
    """
    today = now.astimezone(KST).date()
    if birthday < today:
        raise RuleViolation("BIRTHDAY_PASSED")
    if (birthday - today).days > limits.birthday_max_days:
        raise RuleViolation("BIRTHDAY_TOO_FAR")
    if deadline_at <= now:
        raise RuleViolation("DEADLINE_IN_PAST")
    birthday_start = datetime(birthday.year, birthday.month, birthday.day, tzinfo=KST)
    if deadline_at >= birthday_start:
        raise RuleViolation("DEADLINE_AFTER_BIRTHDAY")


def check_open_limit(stats: OwnerFundingStats, now: datetime, limits: PolicyLimits) -> None:
    """개설 한도를 검사함. 진행 중(OPEN · PAUSED) 건수와 마지막 생일 펀딩 개설 뒤 경과 일수를 본다.

    예외: ACTIVE_FUNDING_EXISTS, YEARLY_LIMIT.
    """
    if stats.active_count >= limits.active_funding_limit:
        raise RuleViolation("ACTIVE_FUNDING_EXISTS")
    last = stats.last_birthday_opened_at
    if last is not None and now < last + timedelta(days=limits.birthday_interval_days):
        raise RuleViolation("YEARLY_LIMIT")


def find_missing_items(funding: Funding, receiver_exists: bool) -> list[FundingItem]:
    """열기에 필요한 다섯 항목 중 아직 채우지 않은 것을 순서대로 반환함."""
    missing: list[FundingItem] = []
    if funding.gift is None:
        missing.append(FundingItem.GIFT)
    if funding.target_amount is None:
        missing.append(FundingItem.TARGET)
    if not receiver_exists:
        missing.append(FundingItem.RECEIVER)
    if funding.rules is None:
        missing.append(FundingItem.RULES)
    if funding.birthday is None or funding.deadline_at is None:
        missing.append(FundingItem.DEADLINE)
    return missing


def check_ready_to_open(
    funding: Funding, receiver_exists: bool, rule_acknowledged: bool, now: datetime, limits: PolicyLimits
) -> None:
    """펀딩을 열기 직전에 다시 검사함(FR-03, NFR-22).

    순서: 처리 기준 확인 체크 → 빠진 항목 → 목표 범위 → 마감 시각. 앞의 셋은 422, 마감 지남은 409.
    예외: RULE_ACK_REQUIRED, MISSING_ITEMS(missing_fields 포함), TARGET_OUT_OF_RANGE, DEADLINE_PASSED.
    """
    if not rule_acknowledged:
        raise RuleViolation("RULE_ACK_REQUIRED")
    missing = find_missing_items(funding, receiver_exists)
    if missing:
        raise RuleViolation("MISSING_ITEMS", missing)
    assert funding.target_amount is not None and funding.deadline_at is not None  # 빠진 항목 검사에서 보장됨
    validate_target(funding.target_amount, limits)
    if funding.deadline_at <= now:
        raise RuleViolation("DEADLINE_PASSED")


def decide_grade(target_amount: int) -> FundingGrade:
    """목표 금액으로 등급을 정함. 15만 미만 일반, 15만 ~ 30만 고액, 30만 초과 프리미엄(UFR-FUND-090)."""
    if target_amount > PREMIUM_GRADE_EXCLUSIVE_FLOOR:
        return FundingGrade.PREMIUM
    if target_amount >= HIGH_GRADE_FLOOR:
        return FundingGrade.HIGH
    return FundingGrade.NORMAL


def effective_status(funding: Funding, now: datetime) -> FundingStatus:
    """화면에 적용할 상태를 반환함. 진행 중이라도 마감 시각이 지났으면 CLOSED_DEADLINE으로 봄(주기 작업 반영 전 틈)."""
    if funding.status is FundingStatus.OPEN and funding.deadline_at is not None and funding.deadline_at <= now:
        return FundingStatus.CLOSED_DEADLINE
    return funding.status


def history_closed_at(funding: Funding, now: datetime) -> datetime | None:
    """내 펀딩 기록에 보일 끝난 시각을 반환함. 마감이 지났으나 주기 작업이 아직 닫지 않았으면 마감 시각으로 봄."""
    if funding.closed_at is None and effective_status(funding, now) is FundingStatus.CLOSED_DEADLINE:
        return funding.deadline_at
    return funding.closed_at


def progress_percent(total: int, target: int, cap_at_100: bool) -> int:
    """모인 %를 반환함(합계 ÷ 목표 × 100, 내림). 주인공용만 쓰며 100 초과를 그대로 둠(cap_at_100=False)."""
    percent = total * 100 // target if target > 0 else 0
    return min(percent, 100) if cap_at_100 else percent


def decide_applied_rule(funding: Funding, now: datetime) -> AppliedRule | None:
    """종료된 펀딩에 적용되는 처리 기준 한 줄을 정함. 진행 중 · 종료 전이면 None."""
    if effective_status(funding, now) not in CLOSED_STATUSES or funding.target_amount is None:
        return None
    if funding.total_reported < funding.target_amount:
        return AppliedRule.SHORTFALL
    if funding.total_reported > funding.target_amount:
        return AppliedRule.SURPLUS
    return AppliedRule.EXACT


def correction_until(funding: Funding, limits: PolicyLimits) -> datetime | None:
    """정정 가능 마감(종료 + correction_days일)을 반환함. 종료 시각이 없으면 None."""
    if funding.closed_at is None:
        return None
    return funding.closed_at + timedelta(days=limits.correction_days)


def is_correctable(funding: Funding, now: datetime, limits: PolicyLimits) -> bool:
    """정정 가능 여부. 종료 상태 + 종료 뒤 정정 기간 안 + "다 받았어요" 전(FR-22)."""
    until = correction_until(funding, limits)
    return (
        funding.status in CLOSED_STATUSES
        and funding.receipt_confirmed_at is None
        and until is not None
        and now <= until
    )


def build_owner_view(funding: Funding, receiver_exists: bool, now: datetime, limits: PolicyLimits) -> OwnerView:
    """주인공 화면 계산 값을 만듦. 모인 %는 100 초과를 그대로 두고, 빠진 항목은 작성 중일 때만 채움."""
    target = funding.target_amount
    per_person: int | None = None
    if target is not None and funding.expected_friend_count:
        per_person = _round_to_unit(target // funding.expected_friend_count, DISPLAY_ROUND_UNIT)
    missing = find_missing_items(funding, receiver_exists) if funding.status is FundingStatus.DRAFT else []
    percent = progress_percent(funding.total_reported, target, cap_at_100=False) if target else 0
    return OwnerView(
        progress_percent=percent,
        per_person_amount=per_person,
        missing_items=missing,
        applied_rule=decide_applied_rule(funding, now),
        correction_until=correction_until(funding, limits),
        correctable=is_correctable(funding, now, limits),
    )


def decide_next_route(funding: Funding | None, now: datetime, limits: PolicyLimits) -> NextRoute:
    """로그인 직후 이동 화면을 정함. 진행 중 → 펀딩 화면, 정정 가능한 종료 → 정정 입구, 그 밖 → 선물 올리기."""
    if funding is None:
        return NextRoute.GIFT_CREATE
    if funding.status in ACTIVE_STATUSES:
        return NextRoute.FUNDING_HOME
    if is_correctable(funding, now, limits):
        return NextRoute.CLOSED_CORRECTION
    return NextRoute.GIFT_CREATE


def check_receipt_confirmable(funding: Funding, now: datetime, limits: PolicyLimits) -> None:
    """ "다 받았어요"를 누를 수 있는지 검사함. 예외: 종료 전 FUNDING_NOT_CLOSED, 정정 기간 끝 CORRECTION_CLOSED."""
    if funding.status not in CLOSED_STATUSES:
        raise RuleViolation("FUNDING_NOT_CLOSED")
    until = correction_until(funding, limits)
    if until is None or now > until:
        raise RuleViolation("CORRECTION_CLOSED")


def check_pause(funding: Funding) -> None:
    """멈출 수 있는지 검사함. 진행 중(OPEN)만 허용. 예외: FUNDING_NOT_OPEN."""
    if funding.status is not FundingStatus.OPEN:
        raise RuleViolation("FUNDING_NOT_OPEN")


def check_resume(funding: Funding, now: datetime) -> None:
    """되돌릴 수 있는지 검사함. 멈춤 상태 + 마감 시각 전만 허용. 예외: FUNDING_NOT_PAUSED, DEADLINE_PASSED."""
    if funding.status is not FundingStatus.PAUSED:
        raise RuleViolation("FUNDING_NOT_PAUSED")
    if funding.deadline_at is None or funding.deadline_at <= now:
        raise RuleViolation("DEADLINE_PASSED")


def build_public_summary(funding: Funding, now: datetime) -> PublicSummary:
    """share 전용 공개 요약을 만듦. 멈춤이면 상태만 담고 나머지는 비움. 목표 · 가격 · 받을 곳은 넣지 않음."""
    if funding.status is FundingStatus.PAUSED:
        return PublicSummary(funding.funding_id, None, None, None, None, funding.status, None)
    applied = decide_applied_rule(funding, now)
    applied_value: str | None = None
    if funding.rules is not None:
        if applied is AppliedRule.SHORTFALL:
            applied_value = funding.rules.shortfall_rule.value
        elif applied is AppliedRule.SURPLUS:
            applied_value = funding.rules.surplus_rule.value
    return PublicSummary(
        funding_id=funding.funding_id,
        owner_member_id=funding.owner_member_id,
        invite_token=funding.invite_token,
        gift_name=funding.gift.name if funding.gift else None,
        photo_key=funding.gift.photo_key if funding.gift else None,
        status=funding.status,
        applied_rule_value=applied_value,
    )


def classify_photo_keys(photo_keys: list[str], fundings: list[Funding]) -> list[PhotoKeyState]:
    """사진 키별 참조 상태를 정리함. 살아 있는 펀딩이 참조하면 referenced, 아니면 참조 없음(deleted=True)."""
    states: list[PhotoKeyState] = []
    for key in photo_keys:
        matched = [f for f in fundings if f.gift is not None and f.gift.photo_key == key]
        alive = [f for f in matched if f.status is not FundingStatus.PURGED]
        states.append(
            PhotoKeyState(
                photo_key=key,
                referenced=bool(alive),
                funding_ids=[f.funding_id for f in alive],
                funding_status=alive[0].status if alive else None,
                deleted=not alive,
            )
        )
    return states


def classify_fundings(funding_ids: list[str], fundings: list[Funding]) -> list[FundingExistence]:
    """요청한 펀딩 ID 순서대로 존재 여부를 정리함. 행이 없거나(탈퇴 삭제) PURGED면 exists=False(X-01)."""
    by_id = {f.funding_id: f for f in fundings}
    result: list[FundingExistence] = []
    for funding_id in funding_ids:
        found = by_id.get(funding_id)
        if found is None:
            result.append(FundingExistence(funding_id, False, None))
        else:
            result.append(FundingExistence(funding_id, found.status is not FundingStatus.PURGED, found.status))
    return result


def month_floor(value: datetime) -> datetime:
    """시각을 한국 시간 기준 그 달 1일 0시로 낮춤(연월만 남김, D-14 G3)."""
    local = value.astimezone(KST)
    return datetime(local.year, local.month, 1, tzinfo=KST)


def retention_started_at(funding: Funding) -> datetime | None:
    """보관 기간을 세기 시작하는 시각. 종료는 종료 시각, 멈춤은 마감 · 멈춘 시각 중 늦은 때(D-14 G2), 그 밖은 None.

    저장소의 정리 대상 조회(find_purgeable_for_update)가 같은 규칙을 SQL로 씀.
    """
    if funding.status in CLOSED_STATUSES:
        return funding.closed_at
    if funding.status is FundingStatus.PAUSED and funding.paused_at is not None:
        if funding.deadline_at is None:
            return funding.paused_at
        return max(funding.deadline_at, funding.paused_at)
    return None


def _floor_or_none(value: datetime | None) -> datetime | None:
    """값이 있으면 그 달 1일로 낮추고, 없으면 None."""
    return month_floor(value) if value is not None else None


def purge_funding(funding: Funding) -> Funding:
    """보관 기간이 지난 종료 · 멈춘 펀딩을 정리된 상태(PURGED)로 바꾼 새 값을 반환함(NFR-23, D-14 G3).

    지움: 회원 ID · 별명 · 초대 토큰 · 평소 선물값 · 생일 날짜 · 선물 이름 · 쇼핑몰 주소 · 사진 키.
    남김(통계용): 선물 가격 · 목표 금액 · 모인 합계 · 참여 수 · 예상 인원 · 등급 · 처리 기준.
    시각 7개(만든 · 수정 · 연 · 마감 · 종료 · 다 받음 · 멈춘)는 그 달 1일(한국 시간)로 낮춤.
    사진 키를 비우면 share 사진 정리가 참조 없음으로 보고 사진을 지움.
    """
    from dataclasses import replace

    gift = funding.gift
    if gift is not None:
        gift = Gift(name=None, price=gift.price, shop_url=None, photo_key=None)
    return replace(
        funding,
        status=FundingStatus.PURGED,
        owner_member_id=None,
        owner_nickname=None,
        invite_token=None,
        usual_gift_amount=None,
        birthday=None,
        gift=gift,
        created_at=month_floor(funding.created_at),
        updated_at=month_floor(funding.updated_at),
        opened_at=_floor_or_none(funding.opened_at),
        deadline_at=_floor_or_none(funding.deadline_at),
        closed_at=_floor_or_none(funding.closed_at),
        receipt_confirmed_at=_floor_or_none(funding.receipt_confirmed_at),
        paused_at=_floor_or_none(funding.paused_at),
    )
