"""주인공 조회 · 정정 · 다 받았어요 API 시험."""

from datetime import timedelta

from app.domain.model import FundingStatus, ReceiverVisibility, ReportStatus
from tests.fakes import NOW, OTHER, OWNER, World


def _error(response, status, *codes):
    assert response.status_code == status, response.text
    assert response.json()["code"] in codes
    return response.json()


def _closed(world: World, **override):
    """종료 하루 뒤의 펀딩(목표 10만 원) + 받을 곳(가려짐)."""
    funding = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - timedelta(days=1), **override)
    world.seed_receiver(funding.funding_id, ReceiverVisibility.HIDDEN, NOW + timedelta(days=6))
    return funding


# ---------- 주인공 화면 ----------
def test_active_funding_route(world: World):
    """계약: 주인공화면조회#1. 진행 중이면 FUNDING_HOME, 정정 가능한 종료면 CLOSED_CORRECTION, 없으면 GIFT_CREATE."""
    funding = world.seed_funding()
    url = "/internal/v1/fundings/active"
    body = world.client.get(url, params={"memberId": OWNER}, headers=world.internal()).json()
    assert body == {"fundingId": funding.funding_id, "status": "OPEN", "nextRoute": "FUNDING_HOME"}
    other = World()
    closed = _closed(other)
    assert (
        other.client.get(url, params={"memberId": OWNER}, headers=other.internal()).json()["nextRoute"]
        == "CLOSED_CORRECTION"
    )
    assert (
        other.client.get(url, params={"memberId": OWNER}, headers=other.internal()).json()["fundingId"]
        == closed.funding_id
    )
    fresh = World().client.get(url, params={"memberId": OWNER}, headers=world.internal()).json()
    assert fresh == {"fundingId": None, "status": None, "nextRoute": "GIFT_CREATE"}
    stale = World()
    stale.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=30))
    assert (
        stale.client.get(url, params={"memberId": OWNER}, headers=stale.internal()).json()["nextRoute"] == "GIFT_CREATE"
    )
    assert world.client.get(url, params={"memberId": "bad"}, headers=world.internal()).status_code == 422


def test_owner_view_not_found_for_unknown_or_other(world: World):
    """계약: 주인공화면조회#2. 없음 · 남의 펀딩 · 정리됨은 404 FUNDING_NOT_FOUND."""
    funding = world.seed_funding()
    purged = world.seed_funding(
        status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None, invite_token=None
    )
    _error(
        world.client.get(f"/api/v1/fundings/{funding.funding_id}", headers=world.owner(OTHER)), 404, "FUNDING_NOT_FOUND"
    )
    _error(world.client.get(f"/api/v1/fundings/{purged.funding_id}", headers=world.owner()), 404, "FUNDING_NOT_FOUND")
    _error(
        world.client.get("/api/v1/fundings/aaaaaaaa-0000-4000-8000-0000000000ff", headers=world.owner()),
        404,
        "FUNDING_NOT_FOUND",
    )


def test_owner_view_fields_and_uncapped_percent(world: World):
    """계약: 주인공화면조회#3. 주인공용 값(가격 · 목표 · % · 응원자 별명)과 no-store. 모인 %는 100을 넘어도 그대로임."""
    funding = world.seed_funding()
    world.seed_receiver(funding.funding_id)
    world.seed_report(funding.funding_id, 60000, "민수")
    world.seed_report(funding.funding_id, 60000, "지수")
    response = world.client.get(f"/api/v1/fundings/{funding.funding_id}", headers=world.owner())
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    for field in (
        "gift",
        "targetAmount",
        "expectedFriendCount",
        "perPersonAmount",
        "totalReported",
        "progressPercent",
        "ownerContribution",
        "cheerCount",
        "cheererNicknames",
        "rules",
        "birthday",
        "deadlineAt",
        "grade",
        "inviteUrl",
        "receiver",
        "missingItems",
        "closedAt",
        "correctionUntil",
        "correctable",
        "receiptConfirmedAt",
    ):
        assert field in body
    assert body["gift"]["price"] == 100000 and body["totalReported"] == 120000 and body["progressPercent"] == 120
    assert body["cheerCount"] == 2 and body["cheererNicknames"] == ["민수", "지수"]
    assert body["receiver"] == {"type": "TRANSFER_LINK", "maskedValue": "연결됨"}
    assert "qr.kakaopay.com" not in response.text
    assert body["perPersonAmount"] == 20000


def test_owner_view_draft_lists_missing_items(world: World):
    """작성 중 화면은 빠진 항목을 알려 줌."""
    draft = world.seed_draft(target_amount=100000)
    body = world.client.get(f"/api/v1/fundings/{draft.funding_id}", headers=world.owner()).json()
    assert body["missingItems"] == ["GIFT", "RECEIVER", "RULES", "DEADLINE"] and body["gift"] is None


def test_owner_view_shows_closed_when_deadline_passed_before_job(world: World):
    """마감 시각이 지났지만 주기 작업이 아직이면 화면 상태는 CLOSED_DEADLINE임."""
    funding = world.seed_funding(deadline_at=NOW - timedelta(minutes=1))
    assert (
        world.client.get(f"/api/v1/fundings/{funding.funding_id}", headers=world.owner()).json()["status"]
        == "CLOSED_DEADLINE"
    )


# ---------- 정정: 목록 ----------
def test_report_list_not_found(world: World):
    """계약: 정정#1. 없음 · 주인공 아님은 404."""
    funding = _closed(world)
    _error(
        world.client.get(f"/api/v1/fundings/{funding.funding_id}/reports", headers=world.owner(OTHER)),
        404,
        "FUNDING_NOT_FOUND",
    )


def test_report_list_requires_closed(world: World):
    """계약: 정정#2. 종료 전이면 409 FUNDING_NOT_CLOSED."""
    funding = world.seed_funding()
    _error(
        world.client.get(f"/api/v1/fundings/{funding.funding_id}/reports", headers=world.owner()),
        409,
        "FUNDING_NOT_CLOSED",
    )


def test_report_list_ok(world: World):
    """계약: 정정#3. 종료되면 신고 목록 · 합계 · 모인 % · 정정 가능 여부 · 기준을 돌려줌."""
    funding = _closed(world)
    world.seed_report(funding.funding_id, 30000, "민수")
    world.seed_report(funding.funding_id, 20000, "지수", status=ReportStatus.UNCONFIRMED)
    response = world.client.get(f"/api/v1/fundings/{funding.funding_id}/reports", headers=world.owner())
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert [i["nickname"] for i in body["items"]] == ["민수", "지수"]
    assert body["totalReported"] == 30000 and body["targetAmount"] == 100000 and body["progressPercent"] == 30
    assert body["unconfirmedCount"] == 1 and body["correctable"] is True and body["correctionUntil"] is not None
    assert body["rules"] == {
        "shortfallRule": "OWNER_COVERS",
        "surplusRule": "SPEND_ON_GIFT",
        "appliedRule": "SHORTFALL",
    }
    assert {"reportId", "nickname", "amount", "kind", "status", "reportedAt"} <= set(body["items"][0])


# ---------- 정정: 바로잡기 ----------
def _fix(world, funding_id, report_id, body, member=OWNER):
    return world.client.post(
        f"/api/v1/fundings/{funding_id}/reports/{report_id}/corrections", headers=world.owner(member), json=body
    )


def test_correction_not_found(world: World):
    """계약: 정정#4. 펀딩 없음 · 주인공 아님 · 신고 없음은 404."""
    funding = _closed(world)
    report = world.seed_report(funding.funding_id, 30000)
    body = {"type": "AMOUNT_FIX", "amount": 20000}
    _error(_fix(world, funding.funding_id, report.report_id, body, OTHER), 404, "FUNDING_NOT_FOUND")
    _error(_fix(world, funding.funding_id, "bbbbbbbb-0000-4000-8000-0000000000ff", body), 404, "REPORT_NOT_FOUND")
    _error(_fix(world, funding.funding_id, "not-uuid", body), 404, "REPORT_NOT_FOUND")
    stranger = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=1))
    _error(_fix(world, stranger.funding_id, report.report_id, body), 404, "REPORT_NOT_FOUND")  # 다른 펀딩의 신고


def test_correction_blocked_when_not_closed_expired_or_confirmed(world: World):
    """계약: 정정#5. 종료 전 · 정정 기간 끝 · "다 받았어요" 뒤는 409."""
    body = {"type": "AMOUNT_FIX", "amount": 20000}
    open_funding = world.seed_funding()
    r1 = world.seed_report(open_funding.funding_id, 30000)
    _error(_fix(world, open_funding.funding_id, r1.report_id, body), 409, "FUNDING_NOT_CLOSED")
    expired = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - timedelta(days=8))
    r2 = world.seed_report(expired.funding_id, 30000)
    _error(_fix(world, expired.funding_id, r2.report_id, body), 409, "CORRECTION_CLOSED")
    done = world.seed_funding(
        status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - timedelta(days=1), receipt_confirmed_at=NOW
    )
    r3 = world.seed_report(done.funding_id, 30000)
    _error(_fix(world, done.funding_id, r3.report_id, body), 409, "CORRECTION_CLOSED")


def test_correction_amount_fix_and_unconfirmed(world: World):
    """계약: 정정#6. 금액 바로잡기는 합계를 다시 계산하고 원래 금액을 남기며, 확인 안 됨은 합계에서 뺌."""
    funding = _closed(world)
    first = world.seed_report(funding.funding_id, 30000, "민수")
    second = world.seed_report(funding.funding_id, 50000, "지수")
    fixed = _fix(world, funding.funding_id, first.report_id, {"type": "AMOUNT_FIX", "amount": 20000})
    assert fixed.status_code == 200
    body = fixed.json()
    assert body["totalReported"] == 70000 and body["progressPercent"] == 70
    assert body["report"]["amount"] == 20000 and body["report"]["originalAmount"] == 30000
    assert body["rules"]["appliedRule"] == "SHORTFALL"
    marked = _fix(world, funding.funding_id, second.report_id, {"type": "UNCONFIRMED"})
    assert marked.json()["totalReported"] == 20000 and marked.json()["report"]["status"] == "UNCONFIRMED"
    again = _fix(world, funding.funding_id, second.report_id, {"type": "UNCONFIRMED"})
    assert again.status_code == 200 and again.json()["totalReported"] == 20000  # 두 번 표시해도 한 번만 뺌
    assert [c.kind.value for c in world.store.corrections] == ["AMOUNT_FIX", "UNCONFIRMED"]
    _error(_fix(world, funding.funding_id, first.report_id, {"type": "AMOUNT_FIX"}), 422, "INVALID_AMOUNT")
    _error(
        _fix(world, funding.funding_id, first.report_id, {"type": "AMOUNT_FIX", "amount": 1000001}),
        422,
        "INVALID_AMOUNT",
    )
    _error(
        _fix(world, funding.funding_id, second.report_id, {"type": "AMOUNT_FIX", "amount": 1000}),
        422,
        "VALIDATION_FAILED",
    )
    _error(_fix(world, funding.funding_id, first.report_id, {"type": "DELETE"}), 422, "VALIDATION_FAILED")

def test_correction_restore_recovers_total(world: World):
    """확인 안 됨을 되돌리면 ACTIVE로 돌아가고 합계가 원래대로 복구되며 이력 · 측정 기록이 남음."""
    funding = _closed(world)
    world.seed_report(funding.funding_id, 30000, "민수")
    second = world.seed_report(funding.funding_id, 50000, "지수")
    marked = _fix(world, funding.funding_id, second.report_id, {"type": "UNCONFIRMED"})
    assert marked.json()["totalReported"] == 30000
    restored = _fix(world, funding.funding_id, second.report_id, {"type": "RESTORE"})
    assert restored.status_code == 200
    body = restored.json()
    assert body["totalReported"] == 80000 and body["progressPercent"] == 80
    assert body["report"]["status"] == "ACTIVE" and body["report"]["amount"] == 50000
    assert [c.kind.value for c in world.store.corrections] == ["UNCONFIRMED", "RESTORE"]
    assert world.store.corrections[-1].new_amount == 50000
    listed = world.client.get(f"/api/v1/fundings/{funding.funding_id}/reports", headers=world.owner()).json()
    assert listed["totalReported"] == 80000 and listed["unconfirmedCount"] == 0


def test_correction_restore_is_idempotent_on_active(world: World):
    """이미 ACTIVE인 신고를 되돌려도 200이며 합계 · 이력은 그대로임."""
    funding = _closed(world)
    report = world.seed_report(funding.funding_id, 30000, "민수")
    again = _fix(world, funding.funding_id, report.report_id, {"type": "RESTORE"})
    assert again.status_code == 200 and again.json()["totalReported"] == 30000
    assert again.json()["report"]["status"] == "ACTIVE"
    assert world.store.corrections == []
    marked = _fix(world, funding.funding_id, report.report_id, {"type": "UNCONFIRMED"})
    assert marked.json()["totalReported"] == 0
    _fix(world, funding.funding_id, report.report_id, {"type": "RESTORE"})
    twice = _fix(world, funding.funding_id, report.report_id, {"type": "RESTORE"})
    assert twice.json()["totalReported"] == 30000
    assert [c.kind.value for c in world.store.corrections] == ["UNCONFIRMED", "RESTORE"]


def test_correction_restore_rejects_amount_and_bad_state(world: World):
    """되돌리기에 amount가 있으면 422, 주인공이 아니면 404, 종료 전 409, 기간 끝 409."""
    funding = _closed(world)
    report = world.seed_report(funding.funding_id, 30000, "민수", status=ReportStatus.UNCONFIRMED)
    _error(
        _fix(world, funding.funding_id, report.report_id, {"type": "RESTORE", "amount": 30000}),
        422,
        "VALIDATION_FAILED",
    )
    _error(_fix(world, funding.funding_id, report.report_id, {"type": "RESTORE"}, OTHER), 404, "FUNDING_NOT_FOUND")
    open_funding = world.seed_funding()
    r2 = world.seed_report(open_funding.funding_id, 30000, "지수", status=ReportStatus.UNCONFIRMED)
    _error(_fix(world, open_funding.funding_id, r2.report_id, {"type": "RESTORE"}), 409, "FUNDING_NOT_CLOSED")
    expired = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - timedelta(days=8))
    r3 = world.seed_report(expired.funding_id, 30000, "하나", status=ReportStatus.UNCONFIRMED)
    _error(_fix(world, expired.funding_id, r3.report_id, {"type": "RESTORE"}), 409, "CORRECTION_CLOSED")
    assert world.store.corrections == [] and world.store.reports[report.report_id].status is ReportStatus.UNCONFIRMED



# ---------- 정정: 입금 더하기 ----------
def _manual(world, funding_id, body, member=OWNER):
    return world.client.post(f"/api/v1/fundings/{funding_id}/manual-deposits", headers=world.owner(member), json=body)


def test_manual_deposit_not_found(world: World):
    """계약: 정정#7. 없음 · 주인공 아님은 404."""
    funding = _closed(world)
    _error(_manual(world, funding.funding_id, {"nickname": "현금", "amount": 10000}, OTHER), 404, "FUNDING_NOT_FOUND")


def test_manual_deposit_blocked(world: World):
    """계약: 정정#8. 종료 전 · 정정 기간 끝 · "다 받았어요" 뒤는 409."""
    body = {"nickname": "현금", "amount": 10000}
    _error(_manual(world, world.seed_funding().funding_id, body), 409, "FUNDING_NOT_CLOSED")
    expired = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=9))
    _error(_manual(world, expired.funding_id, body), 409, "CORRECTION_CLOSED")
    done = world.seed_funding(
        status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=1), receipt_confirmed_at=NOW
    )
    _error(_manual(world, done.funding_id, body), 409, "CORRECTION_CLOSED")


def test_manual_deposit_created(world: World):
    """계약: 정정#9. MANUAL 신고가 추가되고 합계 · % · 기준을 돌려줌. 친구 신고 수는 늘지 않음."""
    funding = _closed(world)
    response = _manual(world, funding.funding_id, {"nickname": "현금", "amount": 40000})
    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == "MANUAL" and body["totalReported"] == 40000 and body["progressPercent"] == 40
    saved = world.store.fundings[funding.funding_id]
    assert saved.total_reported == 40000 and saved.friend_report_count == 0
    assert world.store.corrections[-1].kind.value == "MANUAL_ADD"
    _error(_manual(world, funding.funding_id, {"nickname": "", "amount": 1}), 422, "NICKNAME_REQUIRED")
    _error(_manual(world, funding.funding_id, {"nickname": "현금", "amount": 0}), 422, "INVALID_AMOUNT")


# ---------- 다 받았어요 ----------
def _receipt(world, funding_id, member=OWNER):
    return world.client.post(f"/api/v1/fundings/{funding_id}/receipt-confirmation", headers=world.owner(member))


def test_receipt_not_owner(world: World):
    """계약: 다받았어요#1. 주인공이 아니면 404."""
    funding = _closed(world)
    _error(_receipt(world, funding.funding_id, OTHER), 404, "FUNDING_NOT_FOUND")


def test_receipt_confirmed_twice_is_idempotent(world: World):
    """계약: 다받았어요#2. 두 번 눌러도 기존 확인 결과를 200으로 돌려줌(시각이 바뀌지 않음)."""
    funding = _closed(world)
    first = _receipt(world, funding.funding_id)
    world.clock.advance(hours=1)
    second = _receipt(world, funding.funding_id)
    assert first.status_code == second.status_code == 200
    assert first.json()["receiptConfirmedAt"] == second.json()["receiptConfirmedAt"]
    assert len([log for log in world.store.logs if log.event_name == "RECEIPT_CONFIRMED"]) == 1


def test_receipt_before_close_is_409(world: World):
    """계약: 다받았어요#3. 종료 전이면 409 FUNDING_NOT_CLOSED."""
    _error(_receipt(world, world.seed_funding().funding_id), 409, "FUNDING_NOT_CLOSED")


def test_receipt_after_correction_period_is_409(world: World):
    """계약: 다받았어요#4. 정정 기간이 끝나면 409 CORRECTION_CLOSED."""
    funding = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=8))
    _error(_receipt(world, funding.funding_id), 409, "CORRECTION_CLOSED")


def test_receipt_confirmed_deletes_receiver(world: World):
    """계약: 다받았어요#5. 확인하면 받을 곳을 삭제하고 receiverDeleted true, surveyLinkCode 키가 있음."""
    funding = _closed(world)
    response = _receipt(world, funding.funding_id)
    assert response.status_code == 200
    body = response.json()
    assert body["receiverDeleted"] is True and "surveyLinkCode" in body and body["rules"]["shortfallRule"]
    assert funding.funding_id not in world.store.receivers
    assert world.store.fundings[funding.funding_id].receipt_confirmed_at == NOW
