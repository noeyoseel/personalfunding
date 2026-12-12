"""member 도메인 규칙 테스트."""
from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.domain import member_rules
from app.domain.member import ActiveFundingSummary, KakaoUserProfile, NextRoute

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize("nickname,expected", [("민지", True), (None, False), ("", False), ("   ", False)])
def test_has_nickname_requires_non_blank_text(nickname, expected):
    assert member_rules.has_nickname(KakaoUserProfile("1001", nickname)) is expected


def test_new_member_uses_random_uuid_and_same_timestamps():
    """회원 ID는 UUID이고 가입 시각과 마지막 로그인 시각은 같음."""
    member = member_rules.new_member(KakaoUserProfile("1001", " 민지 "), NOW)
    assert UUID(member.member_id).version == 4
    assert (member.kakao_member_no, member.nickname) == ("1001", "민지")
    assert member.joined_at == member.last_login_at == NOW


def test_new_member_ids_differ():
    profile = KakaoUserProfile("1001", "민지")
    assert member_rules.new_member(profile, NOW).member_id != member_rules.new_member(profile, NOW).member_id


def test_normalize_nickname_truncates_to_column_length():
    assert len(member_rules.normalize_nickname("가" * 150)) == member_rules.NICKNAME_MAX_LENGTH


@pytest.mark.parametrize("route", ["FUNDING_HOME", "CLOSED_CORRECTION", "GIFT_CREATE"])
def test_decide_next_route_keeps_funding_value(route):
    assert member_rules.decide_next_route(ActiveFundingSummary("f-1", "OPEN", route)).value == route


def test_decide_next_route_defaults_to_gift_create_when_summary_missing_or_unknown():
    assert member_rules.decide_next_route(None) is NextRoute.GIFT_CREATE
    assert member_rules.decide_next_route(ActiveFundingSummary(None, None, "SOMETHING_NEW")) is NextRoute.GIFT_CREATE


@pytest.mark.parametrize("attempts,expected", [(11, False), (12, True), (13, True)])
def test_needs_delay_alert_at_threshold(attempts, expected):
    assert member_rules.needs_delay_alert(attempts, 12) is expected
