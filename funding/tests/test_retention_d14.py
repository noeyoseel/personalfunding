"""담당자 결정 D-14(개인정보 보관 공백 G1 ~ G3) 시험.

- G1: 작성 중(DRAFT) 펀딩은 마지막 수정 뒤 draft_retention_days가 지나면 받을 곳 · 신고와 함께 통째로 지움
- G2: 멈춘(PAUSED) 펀딩도 마감 · 멈춘 시각 중 늦은 때부터 report_retention_days가 지나면 정리함
- G3: 정리 때 생일 · 선물 이름 · 사진 키 · 친구 별명을 지우고, 금액 · 상태는 남기며 날짜 · 시각은 그 달 1일(한국 시간)로 낮춤
"""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from app.domain import funding_rules
from app.domain.funding_rules import KST
from app.domain.model import CorrectionKind, CorrectionRecord, FundingStatus
from tests.fakes import LIMITS, NOW, World

BASE = "/internal/v1/fundings"
PHOTO = "k7Qm2xLp9RtV4bNc8sWe1a"
RETENTION = timedelta(days=LIMITS.report_retention_days)


def _member(n: int) -> str:
    """시험용 회원 ID(멈춘 펀딩은 회원별 진행 중 1건 제약이 있어 펀딩마다 다른 회원을 씀)."""
    return f"33333333-3333-4333-8333-{n:012d}"


def _purge(world: World) -> dict:
    response = world.client.post(f"{BASE}/jobs/purge-expired", headers=world.internal())
    assert response.status_code == 200, response.text
    return response.json()


# ---------- 도메인 규칙 ----------
def test_month_floor_uses_korean_calendar_month():
    """연월만 남김: 한국 시간 기준 그 달 1일 0시. UTC로는 11월 30일 16시여도 한국은 12월이라 12월 1일."""
    assert funding_rules.month_floor(datetime(2026, 11, 30, 16, 0, tzinfo=UTC)) == datetime(2026, 12, 1, tzinfo=KST)
    assert funding_rules.month_floor(NOW) == datetime(2026, 12, 1, tzinfo=KST)
    assert funding_rules.month_floor(datetime(2026, 12, 1, tzinfo=KST)) == datetime(2026, 12, 1, tzinfo=KST)


def test_retention_start_is_closed_at_or_later_of_deadline_and_pause():
    """보관 기간 시작점: 종료는 종료 시각, 멈춤은 마감 · 멈춘 시각 중 늦은 때, 그 밖은 없음."""
    world = World()
    early, late = NOW - timedelta(days=10), NOW - timedelta(days=5)
    closed = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=early)
    paused_after = world.seed_funding(status=FundingStatus.PAUSED, deadline_at=early, paused_at=late)
    paused_before = world.seed_funding(status=FundingStatus.PAUSED, deadline_at=late, paused_at=early)
    assert funding_rules.retention_started_at(closed) == early
    assert funding_rules.retention_started_at(paused_after) == late
    assert funding_rules.retention_started_at(paused_before) == late
    assert funding_rules.retention_started_at(world.seed_funding()) is None
    assert funding_rules.retention_started_at(world.seed_draft()) is None


def test_purge_funding_clears_birthday_gift_name_and_photo_keeps_amounts_and_floors_dates():
    """G3: 생일 · 선물 이름 · 사진 키 · 쇼핑몰 주소 · 회원 값은 비우고, 금액 · 등급은 남기고, 시각 7개는 그 달 1일."""
    world = World()
    funding = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL,
        created_at=datetime(2025, 10, 20, 5, tzinfo=UTC),
        updated_at=datetime(2025, 10, 21, 5, tzinfo=UTC),
        opened_at=datetime(2025, 10, 22, 5, tzinfo=UTC),
        deadline_at=datetime(2025, 11, 2, 14, 59, tzinfo=UTC),
        closed_at=datetime(2025, 11, 2, 15, 0, tzinfo=UTC),  # 한국 시간 11월 3일 0시
        receipt_confirmed_at=datetime(2025, 11, 30, 20, 0, tzinfo=UTC),  # 한국 시간 12월 1일 5시
        paused_at=None,
        total_reported=120_000,
        friend_report_count=4,
        usual_gift_amount=30_000,
    )
    purged = funding_rules.purge_funding(funding)
    assert purged.status is FundingStatus.PURGED
    assert purged.birthday is None and purged.owner_member_id is None and purged.owner_nickname is None
    assert purged.invite_token is None and purged.usual_gift_amount is None
    assert purged.gift is not None and purged.gift.name is None and purged.gift.photo_key is None
    assert purged.gift.shop_url is None and purged.gift.price == 100_000
    assert (purged.target_amount, purged.total_reported, purged.friend_report_count) == (100_000, 120_000, 4)
    assert purged.grade is funding.grade and purged.rules == funding.rules
    assert purged.expected_friend_count == funding.expected_friend_count
    october, november = datetime(2025, 10, 1, tzinfo=KST), datetime(2025, 11, 1, tzinfo=KST)
    assert (purged.created_at, purged.updated_at, purged.opened_at) == (october, october, october)
    assert (purged.deadline_at, purged.closed_at) == (november, november)
    assert purged.receipt_confirmed_at == datetime(2025, 12, 1, tzinfo=KST) and purged.paused_at is None


# ---------- G1 작성 중 30일 ----------
def test_draft_untouched_29_days_is_kept(world: World):
    """마지막 수정 뒤 29일이면 남김."""
    draft = world.seed_draft(updated_at=NOW - timedelta(days=29))
    world.seed_receiver(draft.funding_id)
    body = _purge(world)
    assert body["deletedDraftCount"] == 0
    assert draft.funding_id in world.store.fundings and draft.funding_id in world.store.receivers


def test_draft_untouched_30_days_is_deleted_with_receiver(world: World):
    """마지막 수정 뒤 30일이 지나면 펀딩 · 받을 곳을 통째로 지우고, 사진 키는 참조 없음이 되어 share가 지울 수 있음."""
    draft = world.seed_draft(updated_at=NOW - timedelta(days=30), gift=world.seed_funding().gift)
    world.seed_receiver(draft.funding_id)
    body = _purge(world)
    assert body == {"purgedCount": 0, "deletedDraftCount": 1}
    assert draft.funding_id not in world.store.fundings and draft.funding_id not in world.store.receivers
    deleted = [log for log in world.store.logs if log.event_name == "DRAFTS_EXPIRED_DELETED"]
    assert len(deleted) == 1 and deleted[0].funding_id is None and deleted[0].choice == "1"
    status = world.client.post(
        f"{BASE}/photo-key-status",
        headers=world.internal(),
        json={"photoKeys": [PHOTO], "fundingIds": [draft.funding_id]},
    ).json()
    assert status["fundings"] == [{"fundingId": draft.funding_id, "exists": False, "status": None}]
    assert _purge(world)["deletedDraftCount"] == 0  # 다시 불러도 안전함(멱등)


def test_open_and_closed_fundings_are_not_deleted_by_draft_rule(world: World):
    """작성 중 정리는 DRAFT만 대상. 오래 고치지 않은 진행 중 · 최근 종료 펀딩은 그대로임."""
    old = NOW - timedelta(days=100)
    opened = world.seed_funding(updated_at=old, owner_member_id=_member(1))
    closed = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=10), updated_at=old, owner_member_id=_member(2)
    )
    assert _purge(world) == {"purgedCount": 0, "deletedDraftCount": 0}
    assert world.store.fundings[opened.funding_id].status is FundingStatus.OPEN
    assert world.store.fundings[closed.funding_id].status is FundingStatus.CLOSED_GOAL


def test_draft_retention_days_comes_from_policy(world: World):
    """기간은 정책 설정값(draft_retention_days). 10일로 바꾸면 11일 지난 초안을 지움."""
    world.policy.limits = replace(LIMITS, draft_retention_days=10)
    draft = world.seed_draft(updated_at=NOW - timedelta(days=11))
    assert _purge(world)["deletedDraftCount"] == 1 and draft.funding_id not in world.store.fundings


def test_draft_edits_refresh_updated_at(world: World):
    """작성 중 저장(선물 · 목표 · 기준 · 마감 · 받을 곳)은 마지막 수정 시각을 지금으로 바꿈. 30일은 이때부터 다시 셈."""
    head = world.owner()
    steps = [
        ("patch", "gift", {"name": "에어팟", "price": 100000, "shopUrl": "https://shop.example.com/p/1"}),
        ("patch", "target", {"targetAmount": 100000, "expectedFriendCount": 5}),
        ("patch", "rules", {"shortfallRule": "OWNER_COVERS", "surplusRule": "SPEND_ON_GIFT"}),
        ("patch", "deadline", {"birthday": "2026-12-20", "deadlineAt": "2026-12-19T14:59:00Z"}),
        (
            "put",
            "receiver",
            {"type": "BANK_ACCOUNT", "bankCode": "088", "accountNumber": "110-123-45678", "holderName": "김하나"},
        ),
    ]
    for index, (method, tail, body) in enumerate(steps):
        draft = world.seed_draft(updated_at=NOW - timedelta(days=40), owner_member_id=_member(100 + index))
        world.clock.current = NOW + timedelta(minutes=index)
        response = getattr(world.client, method)(
            f"/api/v1/fundings/{draft.funding_id}/{tail}", headers=world.owner(_member(100 + index)), json=body
        )
        assert response.status_code == 200, (tail, response.text)
        assert world.store.fundings[draft.funding_id].updated_at == world.clock.current, tail
    created = world.client.post(
        "/api/v1/fundings", headers=head, json={"occasion": "BIRTHDAY", "ownerNickname": "하나"}
    )
    assert world.store.fundings[created.json()["fundingId"]].updated_at == world.clock.current


# ---------- G2 멈춘 펀딩 ----------
def test_paused_funding_purged_after_retention_from_later_of_deadline_and_pause(world: World):
    """멈춤이 마감보다 늦으면 멈춘 시각, 이르면 마감 시각부터 보관 기간을 셈. 지난 것만 정리함."""
    over, under = RETENTION + timedelta(days=1), RETENTION - timedelta(days=1)
    far = RETENTION + timedelta(days=40)
    pause_later_over = world.seed_funding(
        status=FundingStatus.PAUSED, deadline_at=NOW - far, paused_at=NOW - over, owner_member_id=_member(1)
    )
    pause_later_under = world.seed_funding(
        status=FundingStatus.PAUSED, deadline_at=NOW - far, paused_at=NOW - under, owner_member_id=_member(2)
    )
    pause_earlier_over = world.seed_funding(
        status=FundingStatus.PAUSED, deadline_at=NOW - over, paused_at=NOW - far, owner_member_id=_member(3)
    )
    pause_earlier_under = world.seed_funding(
        status=FundingStatus.PAUSED, deadline_at=NOW - under, paused_at=NOW - far, owner_member_id=_member(4)
    )
    world.seed_report(pause_later_over.funding_id, 20_000, "민수")
    world.seed_receiver(pause_later_over.funding_id)
    assert _purge(world) == {"purgedCount": 2, "deletedDraftCount": 0}
    status = {f.funding_id: f.status for f in world.store.fundings.values()}
    assert status[pause_later_over.funding_id] is FundingStatus.PURGED
    assert status[pause_earlier_over.funding_id] is FundingStatus.PURGED
    assert status[pause_later_under.funding_id] is FundingStatus.PAUSED
    assert status[pause_earlier_under.funding_id] is FundingStatus.PAUSED
    purged = world.store.fundings[pause_later_over.funding_id]
    assert purged.total_reported == 20_000 and purged.paused_at == funding_rules.month_floor(NOW - over)
    assert pause_later_over.funding_id not in world.store.receivers


def test_paused_funding_before_retention_is_kept(world: World):
    """마감 · 멈춤 모두 보관 기간 안이면 그대로 둠."""
    paused = world.seed_funding(status=FundingStatus.PAUSED, deadline_at=NOW - timedelta(days=3), paused_at=NOW)
    world.seed_report(paused.funding_id, 10_000, "지수")
    assert _purge(world)["purgedCount"] == 0
    assert world.store.fundings[paused.funding_id].status is FundingStatus.PAUSED
    assert [r.nickname for r in world.store.reports.values()] == ["지수"]


# ---------- G3 정리 뒤 남는 칸 ----------
def test_purge_keeps_report_amounts_without_nicknames_and_deletes_corrections(world: World):
    """정리하면 신고는 별명만 지우고 금액은 남김(시각은 그 달 1일), 정정 이력은 지움. 다른 펀딩 것은 그대로."""
    old = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - RETENTION - timedelta(days=1))
    other = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=3), owner_member_id=_member(9)
    )
    first = world.seed_report(old.funding_id, 30_000, "민수", reported_at=datetime(2025, 11, 20, 16, tzinfo=UTC))
    second = world.seed_report(old.funding_id, 15_000, "지수", corrected_at=datetime(2025, 11, 25, tzinfo=UTC))
    kept = world.seed_report(other.funding_id, 5_000, "하늘")
    for report_id in (first.report_id, kept.report_id):
        world.store.corrections.append(CorrectionRecord(report_id, CorrectionKind.AMOUNT_FIX, 1, 2, NOW))
    assert _purge(world)["purgedCount"] == 1
    reports = world.store.reports
    assert (reports[first.report_id].nickname, reports[first.report_id].amount) == (None, 30_000)
    assert (reports[second.report_id].nickname, reports[second.report_id].amount) == (None, 15_000)
    assert reports[first.report_id].reported_at == datetime(2025, 11, 1, tzinfo=KST)  # 한국 시간 11월 21일 1시
    assert reports[second.report_id].corrected_at == datetime(2025, 11, 1, tzinfo=KST)
    assert reports[kept.report_id].nickname == "하늘"
    assert [c.report_id for c in world.store.corrections] == [kept.report_id]
    purged = world.store.fundings[old.funding_id]
    assert purged.birthday is None and purged.gift is not None and purged.gift.name is None
    assert purged.gift.price == 100_000 and purged.target_amount == 100_000 and purged.total_reported == 45_000


@pytest.mark.parametrize("status", [FundingStatus.CLOSED_GOAL, FundingStatus.CLOSED_DEADLINE, FundingStatus.PAUSED])
def test_purged_funding_keeps_no_birthday_or_gift_name(world: World, status: FundingStatus):
    """종료 · 멈춤 어느 쪽으로 정리돼도 생일 · 선물 이름 · 사진 키는 남지 않음."""
    long_ago = NOW - RETENTION - timedelta(days=2)
    funding = world.seed_funding(
        status=status,
        birthday=date(2025, 12, 1),
        closed_at=long_ago if status is not FundingStatus.PAUSED else None,
        paused_at=long_ago if status is FundingStatus.PAUSED else None,
        deadline_at=long_ago,
    )
    assert _purge(world)["purgedCount"] == 1
    purged = world.store.fundings[funding.funding_id]
    assert purged.status is FundingStatus.PURGED and purged.birthday is None
    assert purged.gift is not None and (purged.gift.name, purged.gift.photo_key) == (None, None)
