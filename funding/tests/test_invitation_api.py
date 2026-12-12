"""친구용 API 시험: 초대 요약 · 금액 확인 · 받을 곳 · 이벤트. 목표 · 가격 · % 가 응답에 없음을 함께 확인함."""

import json
from datetime import timedelta

from app.domain.model import FundingStatus, ReceiverVisibility
from tests.fakes import NOW, World

FORBIDDEN = {
    "targetAmount",
    "price",
    "giftPrice",
    "progressPercent",
    "perPersonAmount",
    "totalReported",
    "cheererNicknames",
    "remainingAmount",
    "ownerContribution",
    "firstAmount",
}


def _keys(value, found=None):
    """응답 안의 모든 키를 모음."""
    found = set() if found is None else found
    if isinstance(value, dict):
        for key, inner in value.items():
            found.add(key)
            _keys(inner, found)
    elif isinstance(value, list):
        for inner in value:
            _keys(inner, found)
    return found


def _error(response, status, *codes):
    assert response.status_code == status, response.text
    assert response.json()["code"] in codes
    return response.json()


def _url(token, tail=""):
    return f"/api/v1/invitations/{token}{tail}"


# ---------- 요약 ----------
def test_summary_unavailable_for_missing_draft_paused_purged(world: World):
    """계약: 친구용요약조회#1. 없음 · 작성 중 · 멈춤 · 정리됨은 구분 없이 404 FUNDING_UNAVAILABLE."""
    paused = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW)
    draft = world.seed_draft(invite_token="draft-token-0000000000000000")
    purged = world.seed_funding(status=FundingStatus.PURGED, owner_member_id=None, owner_nickname=None)
    for token in (paused.invite_token, draft.invite_token, purged.invite_token, "unknown-token"):
        response = world.client.get(_url(token))
        _error(response, 404, "FUNDING_UNAVAILABLE")
        assert response.headers["x-robots-tag"] == "noindex, nofollow"


def test_summary_has_no_target_price_or_percent(world: World):
    """계약: 친구용요약조회#2. 진행 중 · 종료 요약에 목표 · 가격 · % 없음, 추천 금액은 진행 중에만 있음(no-store)."""
    funding = world.seed_funding()
    world.seed_report(funding.funding_id, 10000, "민수")
    response = world.client.get(_url(funding.invite_token))
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["status"] == "OPEN" and body["ownerNickname"] == "하나" and body["cheerCount"] == 1
    assert body["gift"] == {
        "name": "에어팟",
        "photoUrl": "http://localhost:4566/photo/photos/k7Qm2xLp9RtV4bNc8sWe1a.jpg",
        "shopUrl": "https://shop.example.com/p/1",
    }
    assert body["recommendedAmounts"] == [10000, 20000]
    assert body["rules"]["appliedRule"] is None and "deadlineAt" in body
    assert not (_keys(body) & FORBIDDEN)
    assert "민수" not in response.text  # 다른 친구 이름은 보이지 않음

    closed = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW, total_reported=100000)
    closed_body = world.client.get(_url(closed.invite_token)).json()
    assert closed_body["status"] == "CLOSED_GOAL" and closed_body["recommendedAmounts"] == []
    assert closed_body["rules"]["appliedRule"] == "EXACT"
    expired = world.seed_funding(deadline_at=NOW - timedelta(minutes=1))  # 주기 작업 반영 전 틈
    assert world.client.get(_url(expired.invite_token)).json()["status"] == "CLOSED_DEADLINE"


def test_recommended_amounts_rules(world: World):
    """추천 금액: 1/4 · 1/2 · 1배를 1만 원 단위 반올림, 최소 1만 원, 목표 초과는 목표로, 같은 값은 한 번."""
    big = world.seed_funding(target_amount=400000, expected_friend_count=4)
    assert world.client.get(_url(big.invite_token)).json()["recommendedAmounts"] == [30000, 50000, 100000]
    small = world.seed_funding(target_amount=50000, expected_friend_count=1)
    assert world.client.get(_url(small.invite_token)).json()["recommendedAmounts"] == [10000, 30000, 50000]
    nobody = world.seed_funding(target_amount=100000, expected_friend_count=None)
    assert world.client.get(_url(nobody.invite_token)).json()["recommendedAmounts"] == [10000, 30000, 50000]


# ---------- 금액 확인 ----------
def test_amount_check_requires_open(world: World):
    """계약: 친구용요약조회#3. 진행 중이 아니면 409 FUNDING_CLOSED."""
    closed = world.seed_funding(status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW)
    _error(
        world.client.post(_url(closed.invite_token, "/amount-check"), json={"amount": 10000, "method": "CUSTOM"}),
        409,
        "FUNDING_CLOSED",
    )


def test_amount_check_range(world: World):
    """계약: 친구용요약조회#4. 1원 미만 · 공통 상한 초과는 422 INVALID_AMOUNT."""
    funding = world.seed_funding()
    for amount in (0, 1000001):
        _error(
            world.client.post(_url(funding.invite_token, "/amount-check"), json={"amount": amount, "method": "CUSTOM"}),
            422,
            "INVALID_AMOUNT",
        )


def test_amount_check_returns_single_bit(world: World):
    """계약: 친구용요약조회#5. 응답은 needsConfirm 한 개뿐이며, 목표의 50% 초과 · 확인 금액 이상 · 하루 횟수 초과가 True."""
    funding = world.seed_funding()
    url = _url(funding.invite_token, "/amount-check")
    low = world.client.post(url, json={"amount": 20000, "method": "RECOMMENDED_2"})
    assert (
        low.status_code == 200 and low.json() == {"needsConfirm": False} and low.headers["cache-control"] == "no-store"
    )
    assert world.client.post(url, json={"amount": 50000, "method": "CUSTOM"}).json() == {
        "needsConfirm": False
    }  # 딱 50%는 묻지 않음
    assert world.client.post(url, json={"amount": 50001, "method": "CUSTOM"}).json() == {"needsConfirm": True}
    big = world.seed_funding(target_amount=1000000)
    big_url = _url(big.invite_token, "/amount-check")
    assert world.client.post(big_url, json={"amount": 99999, "method": "CUSTOM"}).json() == {"needsConfirm": False}
    assert world.client.post(big_url, json={"amount": 100000, "method": "CUSTOM"}).json() == {"needsConfirm": True}
    ratio_logs = [log for log in world.store.logs if log.event_name == "AMOUNT_CHECKED"]
    assert ratio_logs and all(
        log.amount is not None and log.amount < 100 for log in ratio_logs
    )  # 원래 금액이 아닌 비율


def test_amount_check_daily_limit_forces_confirmation(world: World):
    """하루 확인 횟수 상한(150)을 넘으면 금액과 관계없이 확인 창을 띄움(목표 역산 방지)."""
    funding = world.seed_funding(target_amount=1000000, deadline_at=NOW + timedelta(days=3))
    url = _url(funding.invite_token, "/amount-check")
    for _ in range(150):
        assert world.client.post(url, json={"amount": 10000, "method": "CUSTOM"}).json() == {"needsConfirm": False}
    assert world.client.post(url, json={"amount": 10000, "method": "CUSTOM"}).json() == {
        "needsConfirm": False
    }  # 150번째까지 센 뒤
    assert world.client.post(url, json={"amount": 10000, "method": "CUSTOM"}).json() == {"needsConfirm": True}
    world.clock.advance(hours=25)  # 24시간이 지나면 다시 셈
    assert world.client.post(url, json={"amount": 10000, "method": "CUSTOM"}).json() == {"needsConfirm": False}


# ---------- 이벤트 ----------
def test_event_always_202_even_for_unknown_funding(world: World):
    """계약: 친구용요약조회#6. 측정 기록 후 202, 없는 펀딩도 같은 202."""
    funding = world.seed_funding()
    ok = world.client.post(_url(funding.invite_token, "/events"), json={"event": "ABUSE_CONTACT_OPENED"})
    missing = world.client.post(_url("nope", "/events"), json={"event": "ABUSE_CONTACT_OPENED"})
    assert ok.status_code == missing.status_code == 202
    assert [log.event_name for log in world.store.logs] == ["ABUSE_CONTACT_OPENED"]
    assert world.client.post(_url(funding.invite_token, "/events"), json={"event": "UNKNOWN_EVENT"}).status_code == 422


# ---------- 받을 곳 ----------
def test_receiver_unavailable(world: World):
    """계약: 받을곳조회#1. 없음 · 작성 중 · 멈춤 · 정리됨은 404 FUNDING_UNAVAILABLE."""
    paused = world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW)
    _error(world.client.get(_url(paused.invite_token, "/receiver")), 404, "FUNDING_UNAVAILABLE")
    _error(world.client.get(_url("nope", "/receiver")), 404, "FUNDING_UNAVAILABLE")


def test_receiver_closed_has_no_value(world: World):
    """계약: 받을곳조회#2. 종료 · 마감 지남 · 숨김이면 값 없이 409 FUNDING_CLOSED."""
    closed = world.seed_funding(status=FundingStatus.CLOSED_GOAL, closed_at=NOW)
    world.seed_receiver(closed.funding_id, ReceiverVisibility.HIDDEN, NOW + timedelta(days=7))
    response = world.client.get(_url(closed.invite_token, "/receiver"))
    _error(response, 409, "FUNDING_CLOSED")
    assert "transferLink" not in response.json() and "accountNumber" not in response.json()
    late = world.seed_funding(deadline_at=NOW - timedelta(minutes=1))
    world.seed_receiver(late.funding_id)
    _error(world.client.get(_url(late.invite_token, "/receiver")), 409, "FUNDING_CLOSED")
    nothing = world.seed_funding()
    _error(world.client.get(_url(nothing.invite_token, "/receiver")), 409, "FUNDING_CLOSED")


def test_receiver_participant_limit(world: World):
    """계약: 받을곳조회#3. 친구 신고 수가 인원 상한(50)에 닿으면 409 PARTICIPANT_LIMIT."""
    full = world.seed_funding(friend_report_count=50)
    world.seed_receiver(full.funding_id)
    _error(world.client.get(_url(full.invite_token, "/receiver")), 409, "PARTICIPANT_LIMIT")


def test_receiver_revealed_link_and_account(world: World):
    """계약: 받을곳조회#4. 링크 또는 계좌 평문 + 안내 코드(no-store), 측정 기록에는 종류만 남음."""
    funding = world.seed_funding()
    world.seed_receiver(funding.funding_id)
    response = world.client.get(_url(funding.invite_token, "/receiver"))
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert (
        response.json()["type"] == "TRANSFER_LINK"
        and response.json()["transferLink"] == "https://qr.kakaopay.com/Ej7wishmoa"
    )
    assert response.json()["guideCode"] == "CHECK_BEFORE_TRANSFER"
    account = world.seed_funding()
    plain = json.dumps(
        {
            "type": "BANK_ACCOUNT",
            "transferLink": None,
            "bankCode": "088",
            "accountNumber": "110-123-45678",
            "holderName": "김하나",
        }
    )
    world.seed_receiver(account.funding_id)
    from dataclasses import replace

    world.store.receivers[account.funding_id] = replace(
        world.store.receivers[account.funding_id],
        receiver_type=world.store.receivers[account.funding_id].receiver_type.__class__("BANK_ACCOUNT"),
        cipher_text=world.cipher.encrypt(plain),
    )
    body = world.client.get(_url(account.invite_token, "/receiver")).json()
    assert body["type"] == "BANK_ACCOUNT" and body["bankName"] == "신한" and body["accountNumber"] == "110-123-45678"
    assert (
        body["holderName"] == "김하나"
        and body["holderNameNoticeCode"] == "OWNER_ENTERED_NAME"
        and body["transferLink"] is None
    )
    assert all("110-123" not in str(log) and "qr.kakaopay" not in str(log) for log in world.store.logs)


def test_receiver_kms_failure_is_503(world: World):
    """복호화 서비스 오류는 503 SAVE_FAILED이며 값이 새지 않음."""
    funding = world.seed_funding()
    world.seed_receiver(funding.funding_id)
    world.cipher.fail = True
    response = world.client.get(_url(funding.invite_token, "/receiver"))
    _error(response, 503, "SAVE_FAILED")
    assert "transfer" not in response.text
