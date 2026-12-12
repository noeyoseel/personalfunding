"""내 펀딩 기록(GET /api/v1/fundings, listMyFundings) 시험. 담당자 결정 D-09, verify-fix-spec S-1 · 2.3."""

from datetime import timedelta

from app.domain import funding_rules
from app.domain.model import FundingStatus
from tests.fakes import NOW, OTHER, OWNER, World

URL = "/api/v1/fundings"
ITEM_FIELDS = {"fundingId", "status", "giftName", "deadlineAt", "closedAt", "receiptConfirmedAt"}


def _seed_history(world: World):
    """주인공의 펀딩 4건(작성 중 1 · 진행 중 1 · 끝남 1 · 받기 마무리 1)과 정리된 1건, 남의 펀딩 1건."""
    old = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL,
        created_at=NOW - timedelta(days=400),
        closed_at=NOW - timedelta(days=380),
        receipt_confirmed_at=NOW - timedelta(days=379),
    )
    closed = world.seed_funding(
        status=FundingStatus.CLOSED_DEADLINE, created_at=NOW - timedelta(days=30), closed_at=NOW - timedelta(days=20)
    )
    opened = world.seed_funding(created_at=NOW - timedelta(days=2))
    world.seed_draft(created_at=NOW - timedelta(hours=1))
    world.seed_funding(status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None)
    world.seed_funding(owner_member_id=OTHER, created_at=NOW - timedelta(days=1))
    return opened, closed, old


# ---------- 단위 ----------
def test_history_closed_at_uses_deadline_when_close_job_not_run_yet():
    """마감이 지났는데 주기 작업이 아직 닫지 않은 진행 중 펀딩은 마감 시각을 끝난 시각으로 봄."""
    world = World()
    late = world.seed_funding(deadline_at=NOW - timedelta(hours=1))
    assert funding_rules.history_closed_at(late, NOW) == NOW - timedelta(hours=1)
    running = world.seed_funding()
    assert funding_rules.history_closed_at(running, NOW) is None
    done = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=3))
    assert funding_rules.history_closed_at(done, NOW) == NOW - timedelta(days=3)


def test_service_lists_only_owner_non_draft_newest_first():
    """조회 서비스: 본인 것만, 작성 중 · 정리됨 제외, 최근 만든 순."""
    world = World()
    opened, closed, old = _seed_history(world)
    result = world.services.query.list_my_fundings(OWNER)
    assert [item.funding_id for item in result.items] == [opened.funding_id, closed.funding_id, old.funding_id]
    assert world.services.query.list_my_fundings("bbbbbbbb-0000-4000-8000-000000000000").items == []


def test_repository_history_query_excludes_draft_and_purged():
    """가짜 저장소도 실제 SQL과 같은 조건(본인 · 작성 중 아님 · 정리 아님 · 최근 순)을 따름."""
    world = World()
    opened, closed, old = _seed_history(world)
    found = world.fundings.find_history_by_member(OWNER)
    assert [f.funding_id for f in found] == [opened.funding_id, closed.funding_id, old.funding_id]


# ---------- API ----------
def test_list_my_fundings_returns_only_mine_without_amounts(world: World):
    """본인 펀딩만, 최근 만든 순, 항목 필드는 6개뿐이며 금액 필드가 없음. no-store."""
    opened, closed, old = _seed_history(world)
    response = world.client.get(URL, headers=world.owner())
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    items = response.json()["items"]
    assert [i["fundingId"] for i in items] == [opened.funding_id, closed.funding_id, old.funding_id]
    assert all(set(i) == ITEM_FIELDS for i in items)
    for word in ("amount", "Amount", "price", "total", "percent"):
        assert word not in response.text
    assert items[0] == {
        "fundingId": opened.funding_id,
        "status": "OPEN",
        "giftName": "에어팟",
        "deadlineAt": "2026-12-12T03:00:00Z",
        "closedAt": None,
        "receiptConfirmedAt": None,
    }
    assert items[1]["status"] == "CLOSED_DEADLINE" and items[1]["receiptConfirmedAt"] is None
    assert items[2]["status"] == "CLOSED_GOAL" and items[2]["receiptConfirmedAt"] is not None


def test_list_my_fundings_hides_other_members(world: World):
    """남의 펀딩은 나오지 않음(다른 회원으로 부르면 그 회원 것만)."""
    _seed_history(world)
    items = world.client.get(URL, headers=world.owner(OTHER)).json()["items"]
    assert len(items) == 1
    assert all(world.store.fundings[i["fundingId"]].owner_member_id == OTHER for i in items)


def test_list_my_fundings_empty_list(world: World):
    """펀딩이 없거나 작성 중 초안뿐이면 빈 목록(200)."""
    assert world.client.get(URL, headers=world.owner()).json() == {"items": []}
    world.seed_draft()
    response = world.client.get(URL, headers=world.owner())
    assert response.status_code == 200 and response.json() == {"items": []}


def test_list_my_fundings_requires_login(world: World):
    """로그인(주인공 헤더)이 없거나 UUID가 아니면 401 UNAUTHORIZED."""
    world.seed_funding()
    for headers in ({}, {"X-Member-Id": "not-uuid"}):
        response = world.client.get(URL, headers=headers)
        assert response.status_code == 401 and response.json()["code"] == "UNAUTHORIZED"
        assert "에어팟" not in response.text


def test_list_my_fundings_applies_effective_status(world: World):
    """마감이 지난 진행 중 펀딩은 CLOSED_DEADLINE과 마감 시각(closedAt)으로 보임(주인공 화면과 같은 판단)."""
    late = world.seed_funding(deadline_at=NOW - timedelta(hours=1))
    item = world.client.get(URL, headers=world.owner()).json()["items"][0]
    assert item["fundingId"] == late.funding_id and item["status"] == "CLOSED_DEADLINE"
    assert item["closedAt"] == "2026-12-11T02:00:00Z"


def test_list_my_fundings_writes_no_activity_log(world: World):
    """조회는 측정 기록을 남기지 않으며 선물 이름도 기록에 없음."""
    _seed_history(world)
    world.client.get(URL, headers=world.owner())
    assert all("에어팟" not in str(log) for log in world.store.logs)
