"""친구 참여 API 시험: 보냈어요 신고 · 내 신고 보기 · 내 신고 고치기."""

from datetime import timedelta

from app.domain.model import FundingStatus, ReceiverVisibility, ReportStatus
from tests.fakes import NOW, World

NEW_ID = "dddddddd-0000-4000-8000-000000000001"


def _error(response, status, *codes):
    assert response.status_code == status, response.text
    assert response.json()["code"] in codes
    return response.json()


def _post(world, token, body=None):
    return world.client.post(
        f"/api/v1/invitations/{token}/reports", json=body or {"reportId": NEW_ID, "nickname": "지수", "amount": 30000}
    )


def _report_url(token, report_id):
    return f"/api/v1/invitations/{token}/reports/{report_id}"


# ---------- 신고 ----------
def test_report_unavailable_funding(world: World):
    """계약: 보냈어요신고#1. 없음 · 작성 중 · 멈춤 · 정리됨은 404 FUNDING_UNAVAILABLE."""
    paused = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW)
    _error(_post(world, paused.invite_token), 404, "FUNDING_UNAVAILABLE")
    _error(_post(world, "unknown"), 404, "FUNDING_UNAVAILABLE")


def test_report_after_close_checks_same_id_first(world: World):
    """계약: 보냈어요신고#2. 종료 · 마감 지난 뒤에는 같은 신고 ID를 먼저 찾아 200(재전송) 또는 409."""
    closed = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW)
    saved = world.seed_report(closed.funding_id, 30000)
    assert (
        _post(
            world, closed.invite_token, {"reportId": saved.report_id, "nickname": "지수", "amount": 30000}
        ).status_code
        == 200
    )
    assert _post(world, closed.invite_token).status_code == 409


def test_report_resend_after_close_keeps_saved_result(world: World):
    """계약: 보냈어요신고#3. 종료 전에 저장된 신고를 다시 보내면 기존 결과 200(합계는 그대로)."""
    funding = world.seed_funding(total_reported=0)
    first = _post(world, funding.invite_token, {"reportId": NEW_ID, "nickname": "지수", "amount": 100000})
    assert first.status_code == 201 and first.json()["closed"] is True
    again = _post(world, funding.invite_token, {"reportId": NEW_ID, "nickname": "지수", "amount": 100000})
    assert again.status_code == 200 and again.json()["reportId"] == NEW_ID and again.json()["closed"] is True
    assert world.store.fundings[funding.funding_id].total_reported == 100000


def test_report_new_after_close_is_409_and_not_saved(world: World):
    """계약: 보냈어요신고#4. 종료 뒤 새 신고는 저장하지 않고 409 FUNDING_CLOSED."""
    closed = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW, total_reported=100000)
    _error(_post(world, closed.invite_token), 409, "FUNDING_CLOSED")
    late = world.seed_funding(deadline_at=NOW - timedelta(minutes=1))
    _error(_post(world, late.invite_token), 409, "FUNDING_CLOSED")
    assert world.store.reports == {}


def test_report_open_funding_checks_existing_then_creates(world: World):
    """계약: 보냈어요신고#5. 진행 중 + 마감 전이면 같은 ID 조회 뒤 201 · 409 · 422 · 503 중 하나."""
    funding = world.seed_funding()
    assert _post(world, funding.invite_token).status_code == 201
    assert (
        _post(world, funding.invite_token, {"reportId": "not-uuid", "nickname": "지수", "amount": 1}).status_code == 422
    )


def test_report_same_id_twice_returns_same_token_without_double_count(world: World):
    """계약: 보냈어요신고#6. 같은 신고 ID를 두 번 보내도 합계는 한 번만 더하고 수정 토큰은 같음."""
    funding = world.seed_funding()
    first = _post(world, funding.invite_token)
    second = _post(world, funding.invite_token)
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["editToken"] == second.json()["editToken"]
    saved = world.store.fundings[funding.funding_id]
    assert saved.total_reported == 30000 and saved.friend_report_count == 1
    assert second.json()["cheerCount"] == 1


def test_report_new_goes_through_validation(world: World):
    """계약: 보냈어요신고#7. 새 신고는 검증을 거쳐 201 또는 오류."""
    funding = world.seed_funding()
    assert _post(world, funding.invite_token).status_code == 201


def test_report_validation_failures(world: World):
    """계약: 보냈어요신고#8. 별명 없음 · 금액 범위 밖은 422, 인원 상한은 409 PARTICIPANT_LIMIT."""
    funding = world.seed_funding()
    token = funding.invite_token
    _error(_post(world, token, {"reportId": NEW_ID, "nickname": "  ", "amount": 1000}), 422, "NICKNAME_REQUIRED")
    _error(_post(world, token, {"reportId": NEW_ID, "nickname": "가" * 11, "amount": 1000}), 422, "NICKNAME_REQUIRED")
    _error(_post(world, token, {"reportId": NEW_ID, "nickname": "지수", "amount": 0}), 422, "INVALID_AMOUNT")
    _error(_post(world, token, {"reportId": NEW_ID, "nickname": "지수", "amount": 1000001}), 422, "INVALID_AMOUNT")
    full = world.seed_funding(friend_report_count=50)
    _error(_post(world, full.invite_token), 409, "PARTICIPANT_LIMIT")
    assert (
        _post(world, token, {"reportId": NEW_ID, "nickname": "지수", "amount": 150000}).status_code == 201
    )  # 목표 초과 금액도 허용
    assert world.store.reports.get(NEW_ID) is not None


def test_report_saved_and_total_updated(world: World):
    """계약: 보냈어요신고#9. 신고 저장 · 합계 갱신 · 측정 기록(비율만)."""
    funding = world.seed_funding()
    response = _post(world, funding.invite_token)
    assert response.status_code == 201
    saved = world.store.reports[NEW_ID]
    assert saved.amount == 30000 and saved.first_amount == 30000 and saved.nickname == "지수"
    assert world.store.fundings[funding.funding_id].total_reported == 30000
    log = next(log for log in world.store.logs if log.event_name == "REPORT_CREATED")
    assert float(log.amount) == 1.5 and "지수" not in str(log)  # 30000 ÷ 1인 부담 20000


def test_report_reaching_goal_closes_funding(world: World):
    """계약: 보냈어요신고#10. 목표에 닿으면 CLOSED_GOAL · 받을 곳 가림(삭제 기한 7일) · closed true."""
    funding = world.seed_funding(total_reported=80000, friend_report_count=2)
    world.seed_receiver(funding.funding_id)
    response = _post(world, funding.invite_token, {"reportId": NEW_ID, "nickname": "지수", "amount": 20000})
    assert response.status_code == 201 and response.json()["closed"] is True
    saved = world.store.fundings[funding.funding_id]
    assert saved.status is FundingStatus.CLOSED_GOAL and saved.closed_at == NOW
    receiver = world.store.receivers[funding.funding_id]
    assert receiver.visibility is ReceiverVisibility.HIDDEN and receiver.delete_due_at == NOW + timedelta(days=7)
    assert [log.event_name for log in world.store.logs].count("FUNDING_CLOSED") == 1
    _error(
        _post(
            world,
            funding.invite_token,
            {"reportId": "eeeeeeee-0000-4000-8000-000000000001", "nickname": "다른", "amount": 1000},
        ),
        409,
        "FUNDING_CLOSED",
    )


def test_report_commit_failure_is_503_and_rolled_back(world: World):
    """계약: 보냈어요신고#11. 커밋이 실패하면 503 SAVE_FAILED이며 신고 · 합계가 남지 않음. 다시 보내면 성공함."""
    funding = world.seed_funding()
    world.uow.fail_commit = True
    _error(_post(world, funding.invite_token), 503, "SAVE_FAILED")
    assert world.store.reports == {} and world.store.fundings[funding.funding_id].total_reported == 0
    world.uow.fail_commit = False
    assert _post(world, funding.invite_token).status_code == 201


def test_report_success_body_no_store(world: World):
    """계약: 보냈어요신고#12. 성공하면 신고 ID · 수정 토큰 · 축하 인원 · 종료 여부와 201(no-store), 모인 %는 없음."""
    funding = world.seed_funding()
    response = _post(world, funding.invite_token)
    assert response.status_code == 201 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"reportId", "editToken", "cheerCount", "closed"}
    assert body["reportId"] == NEW_ID and body["cheerCount"] == 1 and body["closed"] is False
    assert body["editToken"] == world.edit_tokens.sign(NEW_ID)


def test_report_same_id_in_other_funding_is_rejected(world: World):
    """다른 펀딩에 이미 있는 신고 ID로 보내면 422(남의 신고를 건드리지 못함)."""
    a, b = world.seed_funding(), world.seed_funding()
    _post(world, a.invite_token)
    _error(_post(world, b.invite_token), 422, "VALIDATION_FAILED")


# ---------- 내 신고 보기 ----------
def _my(world, **override):
    funding = world.seed_funding(**override)
    report = world.seed_report(funding.funding_id, 30000, "지수")
    return funding, report


def test_get_my_report_token_mismatch(world: World):
    """계약: 신고수정#1. 수정 토큰이 다르면 403 EDIT_TOKEN_MISMATCH(토큰이 없어도 같음)."""
    funding, report = _my(world)
    url = _report_url(funding.invite_token, report.report_id)
    _error(world.client.get(url, headers={"X-Edit-Token": "wrong"}), 403, "EDIT_TOKEN_MISMATCH")
    _error(world.client.get(url), 403, "EDIT_TOKEN_MISMATCH")


def test_get_my_report_not_found_or_unavailable(world: World):
    """계약: 신고수정#2. 신고 없음은 404 REPORT_NOT_FOUND, 볼 수 없는 펀딩은 404 FUNDING_UNAVAILABLE."""
    funding, report = _my(world)
    other = "ffffffff-0000-4000-8000-000000000001"
    _error(
        world.client.get(_report_url(funding.invite_token, other), headers=world.edit_header(other)),
        404,
        "REPORT_NOT_FOUND",
    )
    paused, p_report = _my(world, status=FundingStatus.PAUSED, paused_at=NOW)
    _error(
        world.client.get(
            _report_url(paused.invite_token, p_report.report_id), headers=world.edit_header(p_report.report_id)
        ),
        404,
        "FUNDING_UNAVAILABLE",
    )
    _error(
        world.client.get(_report_url(funding.invite_token, "not-uuid"), headers=world.edit_header("not-uuid")),
        404,
        "REPORT_NOT_FOUND",
    )
    stranger, _ = _my(world)
    _error(
        world.client.get(
            _report_url(stranger.invite_token, report.report_id), headers=world.edit_header(report.report_id)
        ),
        404,
        "REPORT_NOT_FOUND",
    )  # 다른 펀딩 토큰으로는 못 봄


def test_get_my_report_ok(world: World):
    """계약: 신고수정#3. 내 신고의 별명 · 금액 · 수정 가능 여부(no-store). 다른 친구 정보 없음."""
    funding, report = _my(world)
    world.seed_report(funding.funding_id, 10000, "다른친구")
    response = world.client.get(
        _report_url(funding.invite_token, report.report_id), headers=world.edit_header(report.report_id)
    )
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json() == {"reportId": report.report_id, "nickname": "지수", "amount": 30000, "editable": True}
    closed, c_report = _my(world, status=FundingStatus.CLOSED_GOAL, closed_at=NOW)
    body = world.client.get(
        _report_url(closed.invite_token, c_report.report_id), headers=world.edit_header(c_report.report_id)
    ).json()
    assert body["editable"] is False


# ---------- 내 신고 고치기 ----------
def _patch(world, funding, report, body=None, headers="ok"):
    head = world.edit_header(report.report_id) if headers == "ok" else {"X-Edit-Token": "wrong"}
    return world.client.patch(
        _report_url(funding.invite_token, report.report_id),
        headers=head,
        json=body or {"nickname": "지수", "amount": 50000},
    )


def test_update_my_report_token_mismatch(world: World):
    """계약: 신고수정#4. 토큰이 다르면 403 EDIT_TOKEN_MISMATCH이며 신고가 바뀌지 않음."""
    funding, report = _my(world)
    _error(_patch(world, funding, report, headers="bad"), 403, "EDIT_TOKEN_MISMATCH")
    assert world.store.reports[report.report_id].amount == 30000


def test_update_my_report_branches(world: World):
    """계약: 신고수정#5. 토큰이 맞으면 잠금 뒤 200 · 404 · 409 · 422 중 하나."""
    funding, report = _my(world)
    assert _patch(world, funding, report).status_code == 200
    assert _patch(world, funding, report, {"nickname": "", "amount": 1}).status_code == 422


def test_update_my_report_not_found_or_unavailable(world: World):
    """계약: 신고수정#6. 신고 없음 · 볼 수 없는 펀딩은 404."""
    funding, report = _my(world)
    ghost = "ffffffff-0000-4000-8000-000000000002"
    response = world.client.patch(
        _report_url(funding.invite_token, ghost),
        headers=world.edit_header(ghost),
        json={"nickname": "지수", "amount": 1000},
    )
    _error(response, 404, "REPORT_NOT_FOUND")
    paused, p_report = _my(world, status=FundingStatus.PAUSED, paused_at=NOW)
    _error(_patch(world, paused, p_report), 404, "FUNDING_UNAVAILABLE")


def test_update_my_report_after_close_is_409(world: World):
    """계약: 신고수정#7. 종료 · 마감 지남이면 409 FUNDING_CLOSED."""
    closed, report = _my(world, status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW)
    _error(_patch(world, closed, report), 409, "FUNDING_CLOSED")
    late, l_report = _my(world, deadline_at=NOW - timedelta(minutes=1))
    _error(_patch(world, late, l_report), 409, "FUNDING_CLOSED")


def test_update_my_report_edit_limit(world: World):
    """계약: 신고수정#8. 수정은 신고당 3번까지이며 네 번째는 409 EDIT_LIMIT_REACHED."""
    funding, report = _my(world)
    for amount in (31000, 32000, 33000):
        assert _patch(world, funding, report, {"nickname": "지수", "amount": amount}).status_code == 200
    _error(_patch(world, funding, report, {"nickname": "지수", "amount": 34000}), 409, "EDIT_LIMIT_REACHED")
    assert (
        world.store.reports[report.report_id].amount == 33000 and world.store.reports[report.report_id].edit_count == 3
    )
    body = world.client.get(
        _report_url(funding.invite_token, report.report_id), headers=world.edit_header(report.report_id)
    ).json()
    assert body["editable"] is False


def test_update_my_report_validates_new_values(world: World):
    """계약: 신고수정#9. 진행 중이면 새 값 검증을 거쳐 200 또는 422."""
    funding, report = _my(world)
    assert _patch(world, funding, report, {"nickname": "새별명", "amount": 40000}).status_code == 200
    assert _patch(world, funding, report, {"nickname": "새별명", "amount": 0}).status_code == 422


def test_update_my_report_validation_codes(world: World):
    """계약: 신고수정#10. 별명 없음 · 금액 범위 밖은 422 NICKNAME_REQUIRED · INVALID_AMOUNT이며 횟수를 쓰지 않음."""
    funding, report = _my(world)
    _error(_patch(world, funding, report, {"nickname": " ", "amount": 1000}), 422, "NICKNAME_REQUIRED")
    _error(_patch(world, funding, report, {"nickname": "지수", "amount": 1000001}), 422, "INVALID_AMOUNT")
    assert world.store.reports[report.report_id].edit_count == 0


def test_update_my_report_recalculates_total(world: World):
    """계약: 신고수정#11. 합계를 다시 계산하고 신고 ID · 종료 여부를 돌려줌. 수정 이력이 남고 처음 금액은 그대로임."""
    funding, report = _my(world)
    response = _patch(world, funding, report, {"nickname": "새별명", "amount": 50000})
    assert response.status_code == 200 and response.json() == {"reportId": report.report_id, "closed": False}
    saved = world.store.reports[report.report_id]
    assert (
        saved.amount == 50000 and saved.nickname == "새별명" and saved.first_amount == 30000 and saved.edit_count == 1
    )
    assert world.store.fundings[funding.funding_id].total_reported == 50000
    assert (
        world.store.corrections[-1].kind.value == "FRIEND_EDIT" and world.store.corrections[-1].previous_amount == 30000
    )
    _patch(world, funding, report, {"nickname": "새별명", "amount": 20000})
    assert world.store.fundings[funding.funding_id].total_reported == 20000


def test_update_my_report_reaching_goal_closes(world: World):
    """계약: 신고수정#12. 수정으로 목표에 닿으면 CLOSED_GOAL · closed true."""
    funding, report = _my(world)
    world.seed_receiver(funding.funding_id)
    response = _patch(world, funding, report, {"nickname": "지수", "amount": 100000})
    assert response.status_code == 200 and response.json()["closed"] is True
    assert world.store.fundings[funding.funding_id].status is FundingStatus.CLOSED_GOAL
    assert world.store.receivers[funding.funding_id].visibility is ReceiverVisibility.HIDDEN


def test_update_unconfirmed_report_does_not_change_total(world: World):
    """확인 안 됨 신고를 고쳐도 합계는 그대로임."""
    funding = world.seed_funding()
    report = world.seed_report(funding.funding_id, 30000, status=ReportStatus.UNCONFIRMED)
    assert _patch(world, funding, report).status_code == 200
    assert world.store.fundings[funding.funding_id].total_reported == 0
