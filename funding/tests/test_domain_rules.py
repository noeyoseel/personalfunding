"""도메인 규칙 단위 시험(입출력 없는 순수 함수)."""

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain import funding_rules, participation_rules, receiver_rules
from app.domain.model import (
    FundingGrade,
    FundingItem,
    FundingStatus,
    Gift,
    OwnerFundingStats,
    ReceiverSecret,
    ReceiverType,
    RuleViolation,
)
from tests.fakes import LIMITS, NOW, World


def _funding(**override):
    return replace(World().seed_funding(), **override)


@pytest.mark.parametrize(
    ("target", "grade"),
    [
        (50_000, FundingGrade.NORMAL),
        (149_999, FundingGrade.NORMAL),
        (150_000, FundingGrade.HIGH),
        (300_000, FundingGrade.HIGH),
        (300_001, FundingGrade.PREMIUM),
    ],
)
def test_decide_grade_boundaries(target, grade):
    """등급 경계: 15만 미만 일반, 15만 ~ 30만 고액, 30만 초과 프리미엄."""
    assert funding_rules.decide_grade(target) is grade


def test_validate_gift_rules():
    """선물: 이름 1 ~ 40자 · 가격 1원 이상 · 사진 키나 주소 중 하나 · 주소는 http(s)."""
    assert funding_rules.validate_gift(Gift(" 에어팟 ", 1, " https://a.example.com ", None)).name == "에어팟"
    for bad in (
        Gift("", 1, "https://a.example.com", None),
        Gift("가" * 41, 1, "https://a.example.com", None),
        Gift("a", 0, "https://a.example.com", None),
        Gift("a", 1, "javascript:alert(1)", None),
    ):
        with pytest.raises(RuleViolation) as error:
            funding_rules.validate_gift(bad)
        assert error.value.code == "VALIDATION_FAILED"
    with pytest.raises(RuleViolation) as error:
        funding_rules.validate_gift(Gift("a", 1, " ", " "))
    assert error.value.code == "GIFT_SOURCE_REQUIRED"


def test_estimate_burden_rounding_and_guide():
    """1인당 부담액: 원래 값은 내림, 표시값은 천 원 단위 반올림, 평소 선물값 초과 시 안내만."""
    estimate = funding_rules.estimate_burden(100_000, 3, None)
    assert (estimate.per_person_raw, estimate.per_person, estimate.over_usual_gift) == (33_333, 33_000, False)
    assert funding_rules.estimate_burden(100_000, 3, 30_000).over_usual_gift is True
    assert funding_rules.estimate_burden(100_500, 2, 10_000).per_person == 50_000  # 50250 → 50000
    assert funding_rules.estimate_burden(1_000_500, 2, None).per_person == 500_000


def test_deadline_boundaries_use_korean_time():
    """마감: 생일 00:00(한국 시간) 직전은 통과, 그 시각은 위반. 생일은 오늘부터 30일 안."""
    birthday = date(2026, 12, 20)
    funding_rules.validate_deadline(birthday, datetime.fromisoformat("2026-12-19T14:59:59+00:00"), NOW, LIMITS)
    with pytest.raises(RuleViolation) as error:
        funding_rules.validate_deadline(birthday, datetime.fromisoformat("2026-12-19T15:00:00+00:00"), NOW, LIMITS)
    assert error.value.code == "DEADLINE_AFTER_BIRTHDAY"
    with pytest.raises(RuleViolation) as error:  # 한국 날짜로는 12-11 오늘이라 통과하지만 마감이 생일 00:00 이후임
        funding_rules.validate_deadline(date(2026, 12, 11), NOW + timedelta(hours=1), NOW, LIMITS)
    assert error.value.code == "DEADLINE_AFTER_BIRTHDAY"
    funding_rules.validate_deadline(date(2027, 1, 10), NOW + timedelta(hours=1), NOW, LIMITS)  # 정확히 30일째
    with pytest.raises(RuleViolation) as error:
        funding_rules.validate_deadline(date(2027, 1, 11), NOW + timedelta(hours=1), NOW, LIMITS)
    assert error.value.code == "BIRTHDAY_TOO_FAR"


def test_open_limit_checks():
    """개설 한도: 진행 중 1건, 마지막 개설 + 365일."""
    funding_rules.check_open_limit(OwnerFundingStats(0, None, None), NOW, LIMITS)
    funding_rules.check_open_limit(OwnerFundingStats(0, NOW - timedelta(days=365), None), NOW, LIMITS)
    with pytest.raises(RuleViolation) as error:
        funding_rules.check_open_limit(OwnerFundingStats(0, NOW - timedelta(days=364), None), NOW, LIMITS)
    assert error.value.code == "YEARLY_LIMIT"
    with pytest.raises(RuleViolation) as error:
        funding_rules.check_open_limit(OwnerFundingStats(1, None, None), NOW, LIMITS)
    assert error.value.code == "ACTIVE_FUNDING_EXISTS"


def test_find_missing_items_order():
    """빠진 항목은 선물 · 목표 · 받을 곳 · 기준 · 마감 순서로 나옴."""
    draft = World().seed_draft()
    assert funding_rules.find_missing_items(draft, False) == [
        FundingItem.GIFT,
        FundingItem.TARGET,
        FundingItem.RECEIVER,
        FundingItem.RULES,
        FundingItem.DEADLINE,
    ]
    assert funding_rules.find_missing_items(World().seed_funding(), True) == []


def test_progress_percent_cap_and_floor():
    """모인 %는 내림이며 친구용은 100으로 막을 수 있음(주인공용은 막지 않음)."""
    assert funding_rules.progress_percent(33_333, 100_000, False) == 33
    assert funding_rules.progress_percent(150_000, 100_000, False) == 150
    assert funding_rules.progress_percent(150_000, 100_000, True) == 100
    assert funding_rules.progress_percent(1, 0, False) == 0


def test_applied_rule_and_effective_status():
    """처리 기준: 종료 뒤 합계와 목표 비교. 마감 지난 진행 중은 CLOSED_DEADLINE으로 봄."""
    closed = _funding(status=FundingStatus.CLOSED_GOAL, total_reported=100_000)
    assert funding_rules.decide_applied_rule(closed, NOW).value == "EXACT"
    assert funding_rules.decide_applied_rule(replace(closed, total_reported=99_999), NOW).value == "SHORTFALL"
    assert funding_rules.decide_applied_rule(replace(closed, total_reported=100_001), NOW).value == "SURPLUS"
    assert funding_rules.decide_applied_rule(_funding(), NOW) is None
    late = _funding(deadline_at=NOW)
    assert funding_rules.effective_status(late, NOW) is FundingStatus.CLOSED_DEADLINE


def test_correction_window_boundary():
    """정정 기간: 종료 + 7일까지는 가능, 그 뒤 · "다 받았어요" 뒤는 불가."""
    closed = _funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=7))
    assert funding_rules.is_correctable(closed, NOW, LIMITS) is True
    assert funding_rules.is_correctable(closed, NOW + timedelta(seconds=1), LIMITS) is False
    assert funding_rules.is_correctable(replace(closed, receipt_confirmed_at=NOW), NOW, LIMITS) is False


def test_uuid_helpers():
    """ID 도구: UUID 형식 판단과 새 ID가 서로 다름."""
    assert funding_rules.is_valid_uuid(funding_rules.new_funding_id())
    assert not funding_rules.is_valid_uuid("x") and not funding_rules.is_valid_uuid(None)
    assert funding_rules.new_report_id() != funding_rules.new_report_id()


# ---------- 참여 ----------
def test_check_amount_one_bit_rules():
    """금액 확인: 목표 50% 초과 · 공통 확인 금액 이상 · 하루 횟수 초과 중 하나면 True, 남은 금액은 보지 않음."""
    base = _funding(target_amount=400_000, total_reported=390_000)
    assert participation_rules.check_amount(10_000, base, 0, LIMITS).needs_confirm is False  # 남은 금액이 적어도 모름
    assert participation_rules.check_amount(200_000, base, 0, LIMITS).needs_confirm is True
    assert participation_rules.check_amount(100_000, base, 0, LIMITS).needs_confirm is True
    assert participation_rules.check_amount(99_999, base, 0, LIMITS).needs_confirm is False
    assert participation_rules.check_amount(1, base, 150, LIMITS).needs_confirm is False
    assert participation_rules.check_amount(1, base, 151, LIMITS).needs_confirm is True


def test_amount_ratio_hides_original_amount():
    """측정용 비율은 금액 ÷ 1인 부담이며 소수 4자리로 반올림함."""
    funding = _funding(target_amount=100_000, expected_friend_count=3)  # 1인 33333
    assert participation_rules.amount_ratio(10_000, funding) == Decimal("0.3000")
    assert participation_rules.goal_ratio(150_000, funding) == Decimal("1.5000")


def test_participation_validation_order():
    """신고 검증 순서: 별명 → 금액 → 인원 상한."""
    funding = _funding(friend_report_count=50)
    for nickname, amount, code in (
        ("", 1, "NICKNAME_REQUIRED"),
        ("가나", 0, "INVALID_AMOUNT"),
        ("가나", 1_000_001, "INVALID_AMOUNT"),
        ("가나", 1, "PARTICIPANT_LIMIT"),
    ):
        with pytest.raises(RuleViolation) as error:
            participation_rules.validate_report(nickname, amount, funding, LIMITS)
        assert error.value.code == code
    assert participation_rules.validate_report(" 가나 ", 1, replace(funding, friend_report_count=49), LIMITS) == "가나"


def test_total_math_and_goal():
    """합계 계산: 더하기 · 수정 재계산 · 목표 이상이면 도달."""
    assert participation_rules.add_to_total(10, 5) == 15
    assert participation_rules.recalculate_total(100, 30, 50) == 120
    assert participation_rules.is_goal_reached(100, 100) and not participation_rules.is_goal_reached(99, 100)


# ---------- 받을 곳 ----------
def test_mask_and_bank_names():
    """가림값: 링크 "연결됨", 계좌 은행 이름 + 끝 4자리. 모르는 은행 코드는 코드 그대로."""
    bank = ReceiverSecret(ReceiverType.BANK_ACCOUNT, None, "088", "110-123-45678", "김")
    assert receiver_rules.mask(bank) == "신한 ****5678"
    assert receiver_rules.mask(ReceiverSecret(ReceiverType.TRANSFER_LINK, "https://a.b", None, None, None)) == "연결됨"
    assert receiver_rules.bank_name("999") == "999"


def test_validate_receiver_trims_and_rejects():
    """받을 곳 검사: 종류에 맞는 값만 남기고 공백 · 형식 오류를 구분함."""
    link = ReceiverSecret(ReceiverType.TRANSFER_LINK, " https://qr.kakaopay.com/x ", "088", "1", "k")
    clean = receiver_rules.validate_receiver(link, True)
    assert clean.transfer_link == "https://qr.kakaopay.com/x" and clean.bank_code is None
    for value in ("", "https://", "https://a b", "https://" + "a" * 2050):
        with pytest.raises(RuleViolation) as error:
            receiver_rules.validate_receiver(ReceiverSecret(ReceiverType.TRANSFER_LINK, value, None, None, None), True)
        assert error.value.code == "INVALID_LINK"
    with pytest.raises(RuleViolation) as error:
        receiver_rules.validate_receiver(link, False)
    assert error.value.code == "SELF_CHECK_REQUIRED"
    for account in ("12345", "12 34 56", "abcdefgh"):
        with pytest.raises(RuleViolation) as error:
            receiver_rules.validate_receiver(
                ReceiverSecret(ReceiverType.BANK_ACCOUNT, None, "088", account, "김"), None
            )
        assert error.value.code == "INVALID_ACCOUNT"


def _link(value: str) -> ReceiverSecret:
    return ReceiverSecret(ReceiverType.TRANSFER_LINK, value, None, None, None)


def test_transfer_link_allowed_hosts_constant():
    """허용 호스트는 카카오페이 송금 링크 하나뿐임(담당자 결정 ④, 2026-12-12)."""
    assert receiver_rules.ALLOWED_TRANSFER_LINK_HOSTS == ("qr.kakaopay.com",)


@pytest.mark.parametrize(
    "value",
    [
        "https://qr.kakaopay.com/Ej7abc123",
        "https://QR.KAKAOPAY.COM/Ej7abc123",  # 호스트 대소문자는 같은 주소로 봄(DNS 규칙)
        "https://Qr.KakaoPay.com/Ej7abc123?src=share",
    ],
)
def test_transfer_link_kakaopay_host_allowed(value: str):
    """qr.kakaopay.com 링크는 대소문자와 상관없이 통과하고 입력값을 그대로 둠."""
    assert receiver_rules.validate_receiver(_link(value), True).transfer_link == value


@pytest.mark.parametrize(
    "value",
    [
        "https://toss.me/wishmoa",  # 서비스가 끝난 토스 송금 링크
        "https://qr.kakaopay.com.evil.com/x",  # 허용 호스트를 앞에 붙인 다른 호스트
        "https://evil.com/qr.kakaopay.com",  # 경로에만 허용 호스트
        "https://evil.qr.kakaopay.com/x",  # 하위 호스트
        "https://kakaopay.com/x",  # 상위 호스트
        "https://qr.kakaopay.com./x",  # 끝 점
        "https://a@evil.com/x",  # 사용자정보 포함
        "https://qr.kakaopay.com@evil.com/x",  # 사용자정보 자리에 허용 호스트
        "https://user:pw@qr.kakaopay.com/x",  # 허용 호스트여도 사용자정보가 있으면 거절
        "https://qr.kakaopay.com:443/x",  # 포트 표시
        "https://qr.kakaopay.com:8443/x",
        "https://qr.kakaopay.com%2eevil.com/x",  # 인코딩한 점
        "https://qr.kakaopay.com\\@evil.com/x",  # 역슬래시 + 사용자정보
        "https://qr.kakaopay.com:/x",  # 포트 자리가 빈 콜론(e2etest-3 M-1)
        "https://qr.kakaopay.com:",  # 끝 콜론
        "https://qr.kakaopay.com\\evil/x",  # 호스트 안 역슬래시
        "https://qr.kakaopay.com\\/x",
        "https://qr.kakaopay\u3002com/x",  # 전각 마침표(。)
        "https://qr.kakaopay\uff0ecom/x",  # 전각 점(．)
        "https://qr\uff0ekakaopay\uff0ecom/x",
    ],
)
def test_transfer_link_other_host_rejected(value: str):
    """허용 호스트와 정확히 같지 않거나 포트 · 사용자정보가 있으면 UNSUPPORTED_LINK_HOST."""
    with pytest.raises(RuleViolation) as error:
        receiver_rules.validate_receiver(_link(value), True)
    assert error.value.code == "UNSUPPORTED_LINK_HOST"


@pytest.mark.parametrize(
    "value",
    [
        "http://qr.kakaopay.com/x",
        "qr.kakaopay.com/x",
        "ftp://qr.kakaopay.com/x",
        "https://qr.kakaopay.com:abc/x",
        "https://qr.kakaopay.com\uff20evil.com/x",  # 전각 @: 주소 해석 불가(500이 아닌 형식 오류)
        "https://qr.kakaopay.com\uff1a443/x",  # 전각 콜론
    ],
)
def test_transfer_link_format_checked_before_host(value: str):
    """형식(https · 호스트 · 포트 숫자) 오류는 호스트 검사보다 먼저 INVALID_LINK."""
    with pytest.raises(RuleViolation) as error:
        receiver_rules.validate_receiver(_link(value), True)
    assert error.value.code == "INVALID_LINK"


def test_transfer_link_host_checked_before_self_check():
    """허용되지 않은 호스트는 직접 확인 표시보다 먼저 거절함(확인을 눌러도 못 씀)."""
    with pytest.raises(RuleViolation) as error:
        receiver_rules.validate_receiver(_link("https://toss.me/wishmoa"), False)
    assert error.value.code == "UNSUPPORTED_LINK_HOST"


def test_pick_reveal_value_priority():
    """공개 값은 링크가 있으면 링크만, 없으면 계좌만."""
    both = ReceiverSecret(ReceiverType.TRANSFER_LINK, "https://a.b", "088", "123456", "김")
    assert receiver_rules.pick_reveal_value(both).account_number is None
    only_bank = ReceiverSecret(ReceiverType.BANK_ACCOUNT, None, "088", "123456", "김")
    assert receiver_rules.pick_reveal_value(only_bank).transfer_link is None


def test_photo_url_follows_share_storage_path():
    """사진 주소는 share가 저장하는 경로(photos/{키}.jpg)와 같아야 함. 키가 없으면 None, 끝 슬래시는 한 번만."""
    from app.application.support import photo_url
    from app.domain.model import LinkSettings

    key = "k7Qm2xLp9RtV4bNc8sWe1a"
    for base in ("https://cdn.example/", "https://cdn.example"):
        assert photo_url(LinkSettings("https://app.example/i/", base), key) == f"https://cdn.example/photos/{key}.jpg"
    assert photo_url(LinkSettings("https://app.example/i/", "https://cdn.example"), None) is None
