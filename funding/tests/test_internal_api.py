"""내부 API 시험: 내부 토큰 · 공개 요약 · 사진 키 조회 · 탈퇴 삭제 · 멈춤 · 주기 작업."""

from datetime import timedelta

from app.domain.model import FundingStatus, ReceiverVisibility
from tests.fakes import NOW, OTHER, OWNER, World

BASE = "/internal/v1/fundings"
PAUSE_BODY = {"reasonCode": "FRAUD_REPORTED", "memo": "계약 시험"}


def _error(response, status, *codes):
    assert response.status_code == status, response.text
    assert response.json()["code"] in codes
    return response.json()


# ---------- 내부 토큰 ----------
def test_internal_token_required_on_every_route(world: World):
    """내부 경로 11개는 토큰이 없거나 틀리면 401 INTERNAL_TOKEN_INVALID(본문 검증보다 먼저)."""
    funding = world.seed_funding()
    fid = funding.funding_id
    calls = [
        ("get", f"{BASE}/active?memberId={OWNER}", None),
        ("get", f"{BASE}/invitations/{funding.invite_token}/public-summary", None),
        ("get", f"{BASE}/{fid}/public-summary", None),
        ("post", f"{BASE}/photo-key-status", {"photoKeys": ["a"]}),
        ("post", f"{BASE}/member-deletions", {"memberId": OWNER}),
        ("post", f"{BASE}/{fid}/pause", PAUSE_BODY),
        ("post", f"{BASE}/{fid}/resume", PAUSE_BODY),
        ("post", f"{BASE}/jobs/close-expired", None),
        ("post", f"{BASE}/jobs/purge-receivers", None),
        ("post", f"{BASE}/jobs/purge-expired", None),
    ]
    for method, url, body in calls:
        for headers in ({}, {"X-Internal-Token": "wrong"}):
            response = getattr(world.client, method)(url, headers=headers, **({"json": body} if body else {}))
            _error(response, 401, "INTERNAL_TOKEN_INVALID")
    assert world.client.get(f"{BASE}/active?memberId={OWNER}", headers={"X-Internal-Token": "wrong"}).status_code == 401


def test_owner_route_does_not_accept_internal_token(world: World):
    """내부 토큰으로 주인공 API를 호출할 수 없음(헤더가 다름)."""
    assert world.client.get(f"/api/v1/fundings/{OWNER}", headers=world.internal()).status_code == 401


# ---------- 공개 요약 ----------
def test_public_summary_by_token_not_found(world: World):
    """계약: 공개요약조회#1. 없음 · 작성 중 · 정리됨은 404 FUNDING_NOT_FOUND."""
    draft = world.seed_draft(invite_token="draft-token-0000000000000000")
    purged = world.seed_funding(status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None)
    for token in ("unknown", draft.invite_token, purged.invite_token):
        _error(
            world.client.get(f"{BASE}/invitations/{token}/public-summary", headers=world.internal()),
            404,
            "FUNDING_NOT_FOUND",
        )


def test_public_summary_paused_has_status_only(world: World):
    """계약: 공개요약조회#2. 멈춤은 상태 PAUSED만 담고 선물 정보는 비움."""
    paused = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW)
    body = world.client.get(f"{BASE}/invitations/{paused.invite_token}/public-summary", headers=world.internal()).json()
    assert body["status"] == "PAUSED" and body["giftName"] is None and body["photoKey"] is None
    assert body["inviteToken"] is None and body["ownerMemberId"] is None


def test_public_summary_open_and_closed(world: World):
    """계약: 공개요약조회#3. 진행 중 · 종료는 선물 이름 · 사진 키 · 상태 · 처리 결과를 담고 목표 · 가격 · 받을 곳은 없음."""
    opened = world.seed_funding()
    body = world.client.get(f"{BASE}/invitations/{opened.invite_token}/public-summary", headers=world.internal()).json()
    assert body["status"] == "OPEN" and body["giftName"] == "에어팟" and body["photoKey"] == "k7Qm2xLp9RtV4bNc8sWe1a"
    assert body["appliedRule"] is None and body["ownerMemberId"] == OWNER and body["inviteToken"] == opened.invite_token
    assert not ({"targetAmount", "price", "receiver", "totalReported"} & set(body))
    closed = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW, total_reported=30000)
    assert (
        world.client.get(f"{BASE}/invitations/{closed.invite_token}/public-summary", headers=world.internal()).json()[
            "appliedRule"
        ]
        == "OWNER_COVERS"
    )
    surplus = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW, total_reported=130000)
    assert (
        world.client.get(f"{BASE}/invitations/{surplus.invite_token}/public-summary", headers=world.internal()).json()[
            "appliedRule"
        ]
        == "SPEND_ON_GIFT"
    )


def test_public_summary_by_funding_id(world: World):
    """계약: 공개요약조회#4, 공개요약조회#5. 펀딩 ID로도 같은 규칙: 없음 · 작성 중 · 정리됨 404, 그 밖은 같은 요약."""
    draft = world.seed_draft()
    _error(
        world.client.get(f"{BASE}/{draft.funding_id}/public-summary", headers=world.internal()),
        404,
        "FUNDING_NOT_FOUND",
    )
    _error(world.client.get(f"{BASE}/not-uuid/public-summary", headers=world.internal()), 404, "FUNDING_NOT_FOUND")
    closed = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW, total_reported=100000)
    by_id = world.client.get(f"{BASE}/{closed.funding_id}/public-summary", headers=world.internal())
    by_token = world.client.get(f"{BASE}/invitations/{closed.invite_token}/public-summary", headers=world.internal())
    assert (
        by_id.status_code == 200 and by_id.json() == by_token.json() and by_id.json()["fundingId"] == closed.funding_id
    )


def test_photo_key_status(world: World):
    """계약: 공개요약조회#6. 사진 키별 참조 여부와 펀딩별 존재 여부를 함께 돌려줌."""
    alive = world.seed_funding()
    purged = world.seed_funding(status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None)
    body = world.client.post(
        f"{BASE}/photo-key-status",
        headers=world.internal(),
        json={
            "photoKeys": ["k7Qm2xLp9RtV4bNc8sWe1a", "Zz9Yy8Xx7Ww6Vv5Uu4Tt3S"],
            "fundingIds": [alive.funding_id, purged.funding_id, "aaaaaaaa-0000-4000-8000-0000000000ff"],
        },
    ).json()
    first, second = body["items"]
    assert (
        first["referenced"] is True and first["fundingIds"] == [alive.funding_id] and first["fundingStatus"] == "OPEN"
    )
    assert second["referenced"] is False and second["deleted"] is True
    assert [f["exists"] for f in body["fundings"]] == [True, False, False]
    only_ids = world.client.post(
        f"{BASE}/photo-key-status", headers=world.internal(), json={"photoKeys": [], "fundingIds": [alive.funding_id]}
    )
    assert only_ids.status_code == 200 and only_ids.json()["items"] == []
    _error(
        world.client.post(f"{BASE}/photo-key-status", headers=world.internal(), json={"photoKeys": []}),
        422,
        "VALIDATION_FAILED",
    )
    _error(
        world.client.post(f"{BASE}/photo-key-status", headers=world.internal(), json={"photoKeys": ["k"] * 501}),
        422,
        "VALIDATION_FAILED",
    )
    _error(
        world.client.post(
            f"{BASE}/photo-key-status", headers=world.internal(), json={"photoKeys": [], "fundingIds": ["bad"]}
        ),
        422,
        "VALIDATION_FAILED",
    )


# ---------- 탈퇴 삭제 ----------
def test_member_deletion_without_fundings_is_empty(world: World):
    """계약: 탈퇴삭제#1. 펀딩이 없으면(이미 삭제됨 · 만든 적 없음) 빈 목록 · 0건 200."""
    response = world.client.post(f"{BASE}/member-deletions", headers=world.internal(), json={"memberId": OWNER})
    assert response.status_code == 200 and response.json() == {"deletedFundingIds": [], "deletedCount": 0}
    _error(
        world.client.post(f"{BASE}/member-deletions", headers=world.internal(), json={"memberId": "bad"}),
        422,
        "VALIDATION_FAILED",
    )


def test_member_deletion_removes_everything(world: World):
    """계약: 탈퇴삭제#2. 받을 곳 · 신고 · 펀딩을 삭제하고 ID 목록 · 건수를 돌려줌. 다른 회원 것은 남음."""
    mine = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW)
    world.seed_receiver(mine.funding_id)
    world.seed_report(mine.funding_id, 10000)
    draft = world.seed_draft(owner_member_id=OWNER)
    theirs = world.seed_funding(owner_member_id=OTHER)
    response = world.client.post(f"{BASE}/member-deletions", headers=world.internal(), json={"memberId": OWNER})
    assert response.status_code == 200 and response.json()["deletedCount"] == 2
    assert set(response.json()["deletedFundingIds"]) == {mine.funding_id, draft.funding_id}
    assert (
        set(world.store.fundings) == {theirs.funding_id} and world.store.reports == {} and world.store.receivers == {}
    )
    assert all(OWNER not in str(log) for log in world.store.logs)
    again = world.client.post(f"{BASE}/member-deletions", headers=world.internal(), json={"memberId": OWNER})
    assert again.json() == {"deletedFundingIds": [], "deletedCount": 0}  # 멱등


# ---------- 멈춤 · 되돌리기 ----------
def _pause(world, funding_id, **headers):
    return world.client.post(
        f"{BASE}/{funding_id}/pause", headers=world.internal(**{"X-Operator-Id": "op-1", **headers}), json=PAUSE_BODY
    )


def _resume(world, funding_id):
    return world.client.post(
        f"{BASE}/{funding_id}/resume",
        headers=world.internal(**{"X-Operator-Id": "op-1"}),
        json={"reasonCode": "MISTAKEN_PAUSE", "memo": "계약 시험"},
    )


def test_pause_unknown_is_404(world: World):
    """계약: 펀딩멈춤#1. 없음은 404 FUNDING_NOT_FOUND. 운영자 ID가 없으면 401."""
    _error(_pause(world, "aaaaaaaa-0000-4000-8000-0000000000ff"), 404, "FUNDING_NOT_FOUND")
    funding = world.seed_funding()
    response = world.client.post(f"{BASE}/{funding.funding_id}/pause", headers=world.internal(), json=PAUSE_BODY)
    _error(response, 401, "UNAUTHORIZED")


def test_pause_twice_is_idempotent(world: World):
    """계약: 펀딩멈춤#2. 이미 멈춤이면 기존 결과 PAUSED와 200(멈춘 시각 그대로)."""
    funding = world.seed_funding()
    first = _pause(world, funding.funding_id)
    world.clock.advance(hours=1)
    second = _pause(world, funding.funding_id)
    assert first.status_code == second.status_code == 200 and second.json()["status"] == "PAUSED"
    assert first.json()["changedAt"] == second.json()["changedAt"]


def test_pause_requires_open(world: World):
    """계약: 펀딩멈춤#3. 작성 중 · 종료는 409 FUNDING_NOT_OPEN, 정리됨은 404."""
    draft = world.seed_draft()
    closed = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW)
    _error(_pause(world, draft.funding_id), 409, "FUNDING_NOT_OPEN")
    _error(_pause(world, closed.funding_id), 409, "FUNDING_NOT_OPEN")
    purged = world.seed_funding(status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None)
    _error(_pause(world, purged.funding_id), 404, "FUNDING_NOT_FOUND")


def test_pause_hides_receiver_and_records_reason_only(world: World):
    """계약: 펀딩멈춤#4. 진행 중이면 PAUSED로 바꾸고 받을 곳을 숨김. 이유 코드만 저장하고 메모는 저장하지 않음."""
    funding = world.seed_funding()
    world.seed_receiver(funding.funding_id)
    response = _pause(world, funding.funding_id)
    assert (
        response.status_code == 200
        and response.json()["status"] == "PAUSED"
        and response.json()["fundingId"] == funding.funding_id
    )
    saved = world.store.fundings[funding.funding_id]
    assert saved.status is FundingStatus.PAUSED and saved.paused_at == NOW and saved.status_reason == "FRAUD_REPORTED"
    receiver = world.store.receivers[funding.funding_id]
    assert receiver.visibility is ReceiverVisibility.HIDDEN and receiver.delete_due_at == NOW + timedelta(days=7)
    assert all("계약 시험" not in str(log) for log in world.store.logs)
    friend_view = world.client.get(f"/api/v1/invitations/{funding.invite_token}")
    assert friend_view.status_code == 404  # 친구에게는 멈춤을 구분해 알리지 않음
    _error(
        world.client.post(
            f"{BASE}/{funding.funding_id}/pause",
            headers=world.internal(**{"X-Operator-Id": "op"}),
            json={"reasonCode": "UNKNOWN"},
        ),
        422,
        "VALIDATION_FAILED",
    )


def test_resume_blocked(world: World):
    """계약: 펀딩멈춤#5. 멈춤이 아니면 409 FUNDING_NOT_PAUSED, 마감이 지났으면 409 DEADLINE_PASSED."""
    _error(_resume(world, world.seed_funding().funding_id), 409, "FUNDING_NOT_PAUSED")
    expired = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW, deadline_at=NOW - timedelta(hours=1))
    _error(_resume(world, expired.funding_id), 409, "DEADLINE_PASSED")


def test_resume_restores_open_and_receiver(world: World):
    """계약: 펀딩멈춤#6. 되돌리면 OPEN으로 복귀하고 받을 곳이 다시 보임."""
    funding = world.seed_funding()
    world.seed_receiver(funding.funding_id)
    _pause(world, funding.funding_id)
    response = _resume(world, funding.funding_id)
    assert response.status_code == 200 and response.json()["status"] == "OPEN"
    saved = world.store.fundings[funding.funding_id]
    assert saved.status is FundingStatus.OPEN and saved.paused_at is None
    receiver = world.store.receivers[funding.funding_id]
    assert receiver.visibility is ReceiverVisibility.VISIBLE and receiver.delete_due_at is None
    assert world.client.get(f"/api/v1/invitations/{funding.invite_token}").status_code == 200


# ---------- 주기 작업 ----------
def test_close_expired_closes_past_deadline(world: World):
    """계약: 마감일괄종료#1. 마감이 지난 진행 중 펀딩을 CLOSED_DEADLINE으로 닫고 받을 곳을 가림."""
    late = world.seed_funding(deadline_at=NOW - timedelta(minutes=1))
    world.seed_receiver(late.funding_id)
    fresh = world.seed_funding()
    paused = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW, deadline_at=NOW - timedelta(minutes=1))
    response = world.client.post(f"{BASE}/jobs/close-expired", headers=world.internal())
    assert response.status_code == 200 and response.json() == {"closedCount": 1}
    assert world.store.fundings[late.funding_id].status is FundingStatus.CLOSED_DEADLINE
    assert world.store.fundings[late.funding_id].closed_at == NOW
    assert world.store.receivers[late.funding_id].visibility is ReceiverVisibility.HIDDEN
    assert world.store.fundings[fresh.funding_id].status is FundingStatus.OPEN
    assert world.store.fundings[paused.funding_id].status is FundingStatus.PAUSED
    assert world.client.post(f"{BASE}/jobs/close-expired", headers=world.internal()).json() == {
        "closedCount": 0
    }  # 멱등


def test_close_expired_counts_all_with_small_batches(world: World):
    """계약: 마감일괄종료#2. 시드한 건수만큼 closedCount를 돌려주며 배치가 작아도 모두 닫음."""
    from dataclasses import replace

    world.policy.limits = replace(world.policy.limits, job_batch_size=2)
    for index in range(5):
        member = f"{index + 1}0000000-0000-4000-8000-000000000000"
        world.seed_funding(deadline_at=NOW - timedelta(minutes=1), owner_member_id=member)
    assert world.client.post(f"{BASE}/jobs/close-expired", headers=world.internal()).json() == {"closedCount": 5}
    assert sum(1 for log in world.store.logs if log.event_name == "FUNDING_CLOSED") == 5


def test_purge_receivers_deletes_due_ones(world: World):
    """계약: 보관기한정리#1. 삭제 기한이 지난 받을 곳만 삭제하고 건수를 돌려줌."""
    due = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=8))
    waiting = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW)
    visible = world.seed_funding()
    world.seed_receiver(due.funding_id, ReceiverVisibility.HIDDEN, NOW - timedelta(minutes=1))
    world.seed_receiver(waiting.funding_id, ReceiverVisibility.HIDDEN, NOW + timedelta(days=1))
    world.seed_receiver(visible.funding_id)
    response = world.client.post(f"{BASE}/jobs/purge-receivers", headers=world.internal())
    assert response.status_code == 200 and response.json() == {"deletedCount": 1}
    assert set(world.store.receivers) == {waiting.funding_id, visible.funding_id}
    assert sum(1 for log in world.store.logs if log.event_name == "RECEIVER_PURGED") == 1


def test_purge_expired_clears_personal_values(world: World):
    """계약: 보관기한정리#2. 보관 기간이 지난 종료 펀딩은 PURGED 처리(개인 식별 값 · 신고 별명 비움)하고 건수를 돌려줌."""
    old = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=366))
    world.seed_receiver(old.funding_id)
    world.seed_report(old.funding_id, 10000, "민수")
    recent = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=10), owner_member_id=OTHER
    )
    response = world.client.post(f"{BASE}/jobs/purge-expired", headers=world.internal())
    assert response.status_code == 200 and response.json() == {"purgedCount": 1, "deletedDraftCount": 0}
    purged = world.store.fundings[old.funding_id]
    assert purged.status is FundingStatus.PURGED and purged.owner_member_id is None and purged.owner_nickname is None
    assert purged.invite_token is None and purged.gift.shop_url is None and purged.gift.photo_key is None  # D-14 G3
    assert [(r.nickname, r.amount) for r in world.store.reports.values()] == [(None, 10000)]  # D-14: 별명만 지움
    assert old.funding_id not in world.store.receivers
    assert world.store.fundings[recent.funding_id].status is FundingStatus.CLOSED_GOAL
    again = world.client.post(f"{BASE}/jobs/purge-expired", headers=world.internal()).json()
    assert again == {"purgedCount": 0, "deletedDraftCount": 0}
    _error(world.client.get(f"/api/v1/fundings/{old.funding_id}", headers=world.owner()), 404, "FUNDING_NOT_FOUND")
