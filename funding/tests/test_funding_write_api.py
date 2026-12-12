"""주인공 쓰기 API 시험: 만들기 · 선물 · 목표 · 부담액 · 기준 · 마감 · 받을 곳 · 열기."""

import json
from dataclasses import replace
from datetime import timedelta

import pytest

from app.domain.model import FundingStatus, ReceiverVisibility
from tests.fakes import NOW, OTHER, OWNER, World

CREATE = {"occasion": "BIRTHDAY", "ownerNickname": "하나"}
GIFT = {"name": "에어팟", "price": 100000, "shopUrl": "https://shop.example.com/p/1"}
LINK = {"type": "TRANSFER_LINK", "transferLink": "https://qr.kakaopay.com/Ej7wishmoa", "ownerConfirmed": True}
BANK = {"type": "BANK_ACCOUNT", "bankCode": "088", "accountNumber": "110-123-45678", "holderName": "김하나"}


def _error(response, status, *codes):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] in codes and "message" in body
    return body


# ---------- 만들기 ----------
def test_create_blocked_by_active_or_yearly_limit(world: World):
    """계약: 선물정보저장#1. 진행 중 펀딩이 있거나 1년 안에 이미 열었으면 409."""
    world.seed_funding()
    _error(world.client.post("/api/v1/fundings", headers=world.owner(), json=CREATE), 409, "ACTIVE_FUNDING_EXISTS")
    other = World()
    other.seed_funding(
        status=FundingStatus.CLOSED_DEADLINE, closed_at=NOW - timedelta(days=30), opened_at=NOW - timedelta(days=100)
    )
    _error(other.client.post("/api/v1/fundings", headers=other.owner(), json=CREATE), 409, "YEARLY_LIMIT")


def test_create_returns_existing_draft_with_200(world: World):
    """계약: 선물정보저장#2. 작성 중 초안이 있으면 새로 만들지 않고 200으로 돌려줌."""
    draft = world.seed_draft()
    response = world.client.post("/api/v1/fundings", headers=world.owner(), json=CREATE)
    assert response.status_code == 200
    assert response.json() == {"fundingId": draft.funding_id, "status": "DRAFT"}
    assert len(world.store.fundings) == 1


def test_create_new_draft_with_201(world: World):
    """계약: 선물정보저장#3. 새 초안은 DRAFT로 저장되고 201이며 측정 기록이 남음."""
    response = world.client.post("/api/v1/fundings", headers=world.owner(), json=CREATE)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "DRAFT"
    saved = world.store.fundings[body["fundingId"]]
    assert saved.owner_member_id == OWNER and saved.owner_nickname == "하나"
    assert [log.event_name for log in world.store.logs] == ["FUNDING_DRAFT_CREATED"]
    assert response.headers["cache-control"] == "no-store"


def test_create_race_returns_draft_made_by_other_request(world: World):
    """동시 요청에서 유일 제약에 걸리면 다른 요청이 만든 초안을 돌려줌."""
    from app.application.ports import RepositoryConflict

    draft = world.seed_draft()
    real_stats = world.fundings.find_owner_stats
    calls = {"n": 0}

    def stale_stats(member_id):
        calls["n"] += 1
        stats = real_stats(member_id)
        return replace(stats, draft=None) if calls["n"] == 1 else stats  # 첫 조회는 초안을 못 봤음

    def conflicting_insert(funding):
        raise RepositoryConflict("uq_funding_member_draft")

    world.fundings.find_owner_stats = stale_stats  # type: ignore[method-assign]
    world.fundings.insert = conflicting_insert  # type: ignore[method-assign]
    response = world.client.post("/api/v1/fundings", headers=world.owner(), json=CREATE)
    assert response.status_code == 200 and response.json()["fundingId"] == draft.funding_id


# ---------- 선물 ----------
def test_gift_not_found_for_unknown_or_other_owner(world: World):
    """계약: 선물정보저장#4. 없음 · 주인공 아님 · UUID 아님은 모두 404 FUNDING_NOT_FOUND."""
    draft = world.seed_draft()
    _error(
        world.client.patch(f"/api/v1/fundings/{draft.funding_id}/gift", headers=world.owner(OTHER), json=GIFT),
        404,
        "FUNDING_NOT_FOUND",
    )
    _error(
        world.client.patch(
            "/api/v1/fundings/aaaaaaaa-0000-4000-8000-0000000000ff/gift", headers=world.owner(), json=GIFT
        ),
        404,
        "FUNDING_NOT_FOUND",
    )
    _error(
        world.client.patch("/api/v1/fundings/not-a-uuid/gift", headers=world.owner(), json=GIFT),
        404,
        "FUNDING_NOT_FOUND",
    )


def test_gift_after_open_is_409(world: World):
    """계약: 선물정보저장#5. 연 뒤에는 선물을 고칠 수 없음."""
    opened = world.seed_funding()
    _error(
        world.client.patch(f"/api/v1/fundings/{opened.funding_id}/gift", headers=world.owner(), json=GIFT),
        409,
        "FUNDING_ALREADY_OPEN",
    )


def test_gift_requires_photo_or_url(world: World):
    """계약: 선물정보저장#6. 사진 키 · 쇼핑몰 주소가 모두 없으면 422 GIFT_SOURCE_REQUIRED."""
    draft = world.seed_draft()
    response = world.client.patch(
        f"/api/v1/fundings/{draft.funding_id}/gift", headers=world.owner(), json={"name": "에어팟", "price": 100000}
    )
    _error(response, 422, "GIFT_SOURCE_REQUIRED")
    bad_url = world.client.patch(
        f"/api/v1/fundings/{draft.funding_id}/gift", headers=world.owner(), json={**GIFT, "shopUrl": "ftp://x y"}
    )
    _error(bad_url, 422, "VALIDATION_FAILED")


def test_gift_saved_with_default_target(world: World):
    """계약: 선물정보저장#7. 저장되면 선물 정보와 목표 기본값(= 가격)을 돌려줌."""
    draft = world.seed_draft()
    response = world.client.patch(
        f"/api/v1/fundings/{draft.funding_id}/gift", headers=world.owner(), json={**GIFT, "photoKey": "k2Qm2xLp9RtV4bNc8sWe1b"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "에어팟" and body["price"] == 100000 and body["defaultTargetAmount"] == 100000
    assert body["photoUrl"] == "http://localhost:4566/photo/photos/k2Qm2xLp9RtV4bNc8sWe1b.jpg"
    assert world.store.fundings[draft.funding_id].gift.photo_key == "k2Qm2xLp9RtV4bNc8sWe1b"


# ---------- 부담액 · 목표 ----------
def test_burden_estimate_returns_raw_display_and_guide(world: World):
    """계약: 선물정보저장#8. 1인당 원래 값 · 표시값 · 안내 코드를 돌려줌."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/burden-estimate"
    response = world.client.get(
        url, headers=world.owner(), params={"targetAmount": 100000, "friendCount": 3, "usualGiftAmount": 10000}
    )
    assert response.status_code == 200
    assert response.json() == {
        "targetAmount": 100000,
        "friendCount": 3,
        "perPersonAmountRaw": 33333,
        "perPersonAmount": 33000,
        "guideCode": "OVER_USUAL_GIFT",
    }
    calm = world.client.get(url, headers=world.owner(), params={"targetAmount": 100000, "friendCount": 5})
    assert calm.json()["guideCode"] is None  # 평소 선물값 기본 5만 원 이하
    bad = world.client.get(url, headers=world.owner(), params={"targetAmount": 10, "friendCount": 5})
    _error(bad, 422, "TARGET_OUT_OF_RANGE")
    _error(
        world.client.get(url, headers=world.owner(), params={"targetAmount": 100000, "friendCount": 0}),
        422,
        "VALIDATION_FAILED",
    )


def test_target_not_owner_or_not_draft(world: World):
    """계약: 선물정보저장#9. 주인공이 아니면 404, 작성 중이 아니면 409."""
    draft = world.seed_draft()
    opened = world.seed_funding(owner_member_id=OTHER)
    body = {"targetAmount": 100000, "expectedFriendCount": 5}
    _error(
        world.client.patch(f"/api/v1/fundings/{draft.funding_id}/target", headers=world.owner(OTHER), json=body),
        404,
        "FUNDING_NOT_FOUND",
    )
    _error(
        world.client.patch(f"/api/v1/fundings/{opened.funding_id}/target", headers=world.owner(OTHER), json=body),
        409,
        "FUNDING_ALREADY_OPEN",
    )


def test_target_out_of_range(world: World):
    """계약: 선물정보저장#10. 최소 미만 · 상한 초과는 422 TARGET_OUT_OF_RANGE."""
    draft = world.seed_draft()
    for amount in (49999, 1000001):
        response = world.client.patch(
            f"/api/v1/fundings/{draft.funding_id}/target", headers=world.owner(), json={"targetAmount": amount}
        )
        _error(response, 422, "TARGET_OUT_OF_RANGE")


def test_target_saved_with_limits(world: World):
    """계약: 선물정보저장#11. 저장되면 목표 · 인원 · 한도를 돌려줌."""
    draft = world.seed_draft()
    response = world.client.patch(
        f"/api/v1/fundings/{draft.funding_id}/target",
        headers=world.owner(),
        json={"targetAmount": 120000, "expectedFriendCount": 4},
    )
    assert response.status_code == 200
    assert response.json() == {
        "targetAmount": 120000,
        "expectedFriendCount": 4,
        "minAmount": 50000,
        "maxAmount": 1000000,
    }
    assert world.store.fundings[draft.funding_id].target_amount == 120000


# ---------- 기준 · 마감 ----------
def test_rules_and_deadline_not_owner_or_not_draft(world: World):
    """계약: 처리기준마감저장#1. 주인공이 아니면 404, 작성 중이 아니면 409."""
    draft = world.seed_draft()
    opened = world.seed_funding(owner_member_id=OTHER)
    rules = {"shortfallRule": "OWNER_COVERS", "surplusRule": "SPEND_ON_GIFT"}
    deadline = {"birthday": "2026-12-20", "deadlineAt": "2026-12-19T14:59:00Z"}
    for path, body in (("rules", rules), ("deadline", deadline)):
        _error(
            world.client.patch(f"/api/v1/fundings/{draft.funding_id}/{path}", headers=world.owner(OTHER), json=body),
            404,
            "FUNDING_NOT_FOUND",
        )
        _error(
            world.client.patch(f"/api/v1/fundings/{opened.funding_id}/{path}", headers=world.owner(OTHER), json=body),
            409,
            "FUNDING_ALREADY_OPEN",
        )


def test_rules_saved(world: World):
    """계약: 처리기준마감저장#2. 두 기준 값이 저장되고 그대로 돌아옴. 하나만 보내면 422."""
    draft = world.seed_draft()
    body = {"shortfallRule": "SWITCH_GIFT", "surplusRule": "OWNER_RETURNS"}
    response = world.client.patch(f"/api/v1/fundings/{draft.funding_id}/rules", headers=world.owner(), json=body)
    assert response.status_code == 200 and response.json() == body
    only_one = world.client.patch(
        f"/api/v1/fundings/{draft.funding_id}/rules", headers=world.owner(), json={"shortfallRule": "SWITCH_GIFT"}
    )
    _error(only_one, 422, "VALIDATION_FAILED")


def test_deadline_rule_violations(world: World):
    """계약: 처리기준마감저장#3. 생일 지남 · 30일 초과 · 마감이 지금 이전 · 마감이 생일 00:00 이후는 422."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/deadline"
    cases = [
        ({"birthday": "2026-12-10", "deadlineAt": "2026-12-12T00:00:00Z"}, "BIRTHDAY_PASSED"),
        ({"birthday": "2027-02-01", "deadlineAt": "2026-12-12T00:00:00Z"}, "BIRTHDAY_TOO_FAR"),
        ({"birthday": "2026-12-20", "deadlineAt": "2026-12-11T02:00:00Z"}, "DEADLINE_IN_PAST"),
        ({"birthday": "2026-12-20", "deadlineAt": "2026-12-19T15:00:00Z"}, "DEADLINE_AFTER_BIRTHDAY"),
    ]
    for body, code in cases:
        _error(world.client.patch(url, headers=world.owner(), json=body), 422, code)
    naive = world.client.patch(
        url, headers=world.owner(), json={"birthday": "2026-12-20", "deadlineAt": "2026-12-19T10:00:00"}
    )
    _error(naive, 422, "VALIDATION_FAILED")  # 시간대 없는 마감 시각은 받지 않음


def test_deadline_saved_in_utc(world: World):
    """계약: 처리기준마감저장#4. 통과하면 생일 · 마감 시각을 저장하고 돌려줌."""
    draft = world.seed_draft()
    body = {"birthday": "2026-12-20", "deadlineAt": "2026-12-19T14:59:00Z"}
    response = world.client.patch(f"/api/v1/fundings/{draft.funding_id}/deadline", headers=world.owner(), json=body)
    assert response.status_code == 200
    assert response.json() == {"birthday": "2026-12-20", "deadlineAt": "2026-12-19T14:59:00Z"}
    assert world.store.fundings[draft.funding_id].deadline_at.isoformat() == "2026-12-19T14:59:00+00:00"


# ---------- 받을 곳 ----------
def test_receiver_not_owner_or_not_draft(world: World):
    """계약: 받을곳저장#1. 주인공이 아니면 404, 작성 중이 아니면 409."""
    draft = world.seed_draft()
    opened = world.seed_funding(owner_member_id=OTHER)
    _error(
        world.client.put(f"/api/v1/fundings/{draft.funding_id}/receiver", headers=world.owner(OTHER), json=LINK),
        404,
        "FUNDING_NOT_FOUND",
    )
    _error(
        world.client.put(f"/api/v1/fundings/{opened.funding_id}/receiver", headers=world.owner(OTHER), json=LINK),
        409,
        "FUNDING_ALREADY_OPEN",
    )


def test_receiver_draft_owner_gets_validation_then_ok(world: World):
    """계약: 받을곳저장#2. 작성 중 펀딩의 주인공은 검증을 거쳐 422 또는 200을 받음."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    assert world.client.put(url, headers=world.owner(), json=LINK).status_code == 200
    assert world.client.put(url, headers=world.owner(), json={**LINK, "transferLink": "ftp://x"}).status_code == 422


def test_receiver_format_errors(world: World):
    """계약: 받을곳저장#3. 링크 형식 · 직접 확인 없음 · 계좌 형식 오류를 코드로 구분함."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    _error(
        world.client.put(url, headers=world.owner(), json={**LINK, "transferLink": "http://insecure.example.com"}),
        422,
        "INVALID_LINK",
    )
    _error(
        world.client.put(
            url, headers=world.owner(), json={"type": "TRANSFER_LINK", "transferLink": LINK["transferLink"]}
        ),
        422,
        "SELF_CHECK_REQUIRED",
    )
    _error(world.client.put(url, headers=world.owner(), json={**BANK, "accountNumber": "abc"}), 422, "INVALID_ACCOUNT")
    _error(world.client.put(url, headers=world.owner(), json={**BANK, "bankCode": "999"}), 422, "INVALID_ACCOUNT")
    _error(world.client.put(url, headers=world.owner(), json={**BANK, "holderName": ""}), 422, "INVALID_ACCOUNT")
    assert world.store.receivers == {}


@pytest.mark.parametrize(
    "link",
    [
        "https://toss.me/wishmoa",
        "https://qr.kakaopay.com.evil.com/x",
        "https://evil.com/qr.kakaopay.com",
        "https://a@evil.com/x",
        "https://qr.kakaopay.com:8443/x",
        "https://qr.kakaopay.com:/x",  # 포트 자리가 빈 콜론(e2etest-3 M-1, 이전에는 200으로 저장됨)
        "https://qr.kakaopay.com\\evil/x",  # 역슬래시(화면 미리 검사와 같은 결과를 서버도 고정)
        "https://qr.kakaopay\u3002com/x",  # 전각 마침표
        "https://qr.kakaopay\uff0ecom/x",  # 전각 점
    ],
)
def test_receiver_unsupported_link_host(world: World, link: str):
    """담당자 결정 ④: 카카오페이 송금 링크(qr.kakaopay.com)가 아니면 422 UNSUPPORTED_LINK_HOST, 저장하지 않음."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    response = world.client.put(url, headers=world.owner(), json={**LINK, "transferLink": link})
    _error(response, 422, "UNSUPPORTED_LINK_HOST")
    assert response.json()["message"] == "카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요"
    assert world.store.receivers == {}
    assert all(link not in str(log) for log in world.store.logs)


def test_receiver_http_kakaopay_is_invalid_link(world: World):
    """허용 호스트여도 https가 아니면 형식 오류(INVALID_LINK)가 먼저임."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    response = world.client.put(url, headers=world.owner(), json={**LINK, "transferLink": "http://qr.kakaopay.com/x"})
    _error(response, 422, "INVALID_LINK")


def test_receiver_unparsable_full_width_link_is_422_not_500(world: World):
    """전각 @ · 콜론처럼 주소 해석이 안 되는 링크는 500이 아닌 422 INVALID_LINK이며 저장하지 않음."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    for link in ("https://qr.kakaopay.com\uff20evil.com/x", "https://qr.kakaopay.com\uff1a443/x"):
        _error(world.client.put(url, headers=world.owner(), json={**LINK, "transferLink": link}), 422, "INVALID_LINK")
    assert world.store.receivers == {}


def test_receiver_kakaopay_upper_case_host_saved(world: World):
    """호스트 대문자(QR.KAKAOPAY.COM)는 같은 주소로 보고 저장함."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    response = world.client.put(
        url, headers=world.owner(), json={**LINK, "transferLink": "https://QR.KAKAOPAY.COM/Ej7"}
    )
    assert response.status_code == 200 and response.json() == {"type": "TRANSFER_LINK", "maskedValue": "연결됨"}


def test_receiver_saved_encrypted_with_mask(world: World):
    """계약: 받을곳저장#4. 통과하면 종류 · 가림값만 돌려주고 평문은 저장하지 않음(no-store)."""
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/receiver"
    response = world.client.put(url, headers=world.owner(), json=BANK)
    assert response.status_code == 200
    assert response.json() == {"type": "BANK_ACCOUNT", "maskedValue": "신한 ****5678"}
    assert response.headers["cache-control"] == "no-store"
    stored = world.store.receivers[draft.funding_id]
    assert "110-123-45678" not in stored.cipher_text and "김하나" not in stored.cipher_text
    assert json.loads(world.cipher.decrypt(stored.cipher_text))["accountNumber"] == "110-123-45678"
    link = world.client.put(url, headers=world.owner(), json=LINK)
    assert link.json() == {"type": "TRANSFER_LINK", "maskedValue": "연결됨"}
    assert all("qr.kakaopay.com" not in str(log) for log in world.store.logs)


def test_receiver_kms_failure_is_503(world: World):
    """암호화 서비스 오류는 503 SAVE_FAILED이며 받을 곳이 저장되지 않음."""
    draft = world.seed_draft()
    world.cipher.fail = True
    response = world.client.put(f"/api/v1/fundings/{draft.funding_id}/receiver", headers=world.owner(), json=LINK)
    _error(response, 503, "SAVE_FAILED")
    assert world.store.receivers == {}


# ---------- 열기 ----------
def _ready_draft(world: World, **override):
    """다섯 항목을 모두 채운 작성 중 펀딩 + 받을 곳."""
    draft = world.seed_draft(
        gift=world.seed_funding().gift,
        target_amount=200000,
        expected_friend_count=4,
        rules=world.store.fundings[next(iter(world.store.fundings))].rules,
        birthday=world.store.fundings[next(iter(world.store.fundings))].birthday,
        deadline_at=NOW + timedelta(days=3),
        **override,
    )
    del world.store.fundings[next(iter(world.store.fundings))]  # 보조로 만든 진행 중 펀딩 제거
    world.seed_receiver(draft.funding_id)
    return draft


def test_open_not_owner_is_404(world: World):
    """계약: 펀딩열기#1. 주인공이 아니면 404."""
    draft = _ready_draft(world)
    _error(
        world.client.post(
            f"/api/v1/fundings/{draft.funding_id}/open", headers=world.owner(OTHER), json={"ruleAcknowledged": True}
        ),
        404,
        "FUNDING_NOT_FOUND",
    )


def test_open_twice_returns_existing_result(world: World):
    """계약: 펀딩열기#2. 이미 열린 펀딩은 기존 토큰 그대로 200."""
    opened = world.seed_funding()
    response = world.client.post(
        f"/api/v1/fundings/{opened.funding_id}/open", headers=world.owner(), json={"ruleAcknowledged": True}
    )
    assert response.status_code == 200
    assert response.json()["inviteToken"] == opened.invite_token
    assert response.json()["inviteUrl"] == f"http://localhost:3000/i/{opened.invite_token}"


def test_open_runs_recheck_and_limit(world: World):
    """계약: 펀딩열기#3. 작성 중 펀딩은 재검사와 개설 한도를 거쳐 200 · 409 · 422 중 하나를 받음."""
    draft = _ready_draft(world)
    url = f"/api/v1/fundings/{draft.funding_id}/open"
    assert world.client.post(url, headers=world.owner(), json={"ruleAcknowledged": False}).status_code == 422
    assert world.client.post(url, headers=world.owner(), json={"ruleAcknowledged": True}).status_code == 200


def test_open_missing_items_and_target_range(world: World):
    """계약: 펀딩열기#4. 빠진 항목은 422 MISSING_ITEMS(missingFields), 목표 범위 위반은 TARGET_OUT_OF_RANGE."""
    draft = world.seed_draft(target_amount=60000)
    body = _error(
        world.client.post(
            f"/api/v1/fundings/{draft.funding_id}/open", headers=world.owner(), json={"ruleAcknowledged": True}
        ),
        422,
        "MISSING_ITEMS",
    )
    assert body["missingFields"] == ["GIFT", "RECEIVER", "RULES", "DEADLINE"]
    ready = _ready_draft(World()) if False else None  # noqa: F841
    other = World()
    full = _ready_draft(other)
    other.store.fundings[full.funding_id] = replace(full, target_amount=10000)
    _error(
        other.client.post(
            f"/api/v1/fundings/{full.funding_id}/open", headers=other.owner(), json={"ruleAcknowledged": True}
        ),
        422,
        "TARGET_OUT_OF_RANGE",
    )
    ack = world.client.post(
        f"/api/v1/fundings/{draft.funding_id}/open", headers=world.owner(), json={"ruleAcknowledged": False}
    )
    _error(ack, 422, "RULE_ACK_REQUIRED")


def test_open_blocked_states_are_409(world: World):
    """계약: 펀딩열기#5. 진행 중 펀딩 있음 · 1년 안에 이미 엶 · 마감 지남은 409."""
    draft = _ready_draft(world)
    url = f"/api/v1/fundings/{draft.funding_id}/open"
    world.seed_funding(status=FundingStatus.PAUSED, paused_at=NOW)  # 멈춤도 진행 중으로 셈
    _error(world.client.post(url, headers=world.owner(), json={"ruleAcknowledged": True}), 409, "ACTIVE_FUNDING_EXISTS")

    yearly = World()
    d2 = _ready_draft(yearly)
    yearly.seed_funding(
        status=FundingStatus.CLOSED_GOAL, closed_at=NOW - timedelta(days=5), opened_at=NOW - timedelta(days=100)
    )
    _error(
        yearly.client.post(
            f"/api/v1/fundings/{d2.funding_id}/open", headers=yearly.owner(), json={"ruleAcknowledged": True}
        ),
        409,
        "YEARLY_LIMIT",
    )

    late = World()
    d3 = _ready_draft(late)
    late.store.fundings[d3.funding_id] = replace(d3, deadline_at=NOW - timedelta(minutes=1))
    _error(
        late.client.post(
            f"/api/v1/fundings/{d3.funding_id}/open", headers=late.owner(), json={"ruleAcknowledged": True}
        ),
        409,
        "DEADLINE_PASSED",
    )


def test_open_success_sets_token_grade_and_log(world: World):
    """계약: 펀딩열기#6. 열면 OPEN · 초대 토큰(128비트 이상) · 등급이 정해지고 측정 기록이 남음."""
    draft = _ready_draft(world)  # 목표 20만 원 → 고액
    response = world.client.post(
        f"/api/v1/fundings/{draft.funding_id}/open",
        headers=world.owner(),
        json={"ruleAcknowledged": True},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "OPEN" and body["grade"] == "HIGH" and len(body["inviteToken"]) >= 22
    saved = world.store.fundings[draft.funding_id]
    assert saved.status is FundingStatus.OPEN and saved.opened_at == NOW
    assert "FUNDING_OPENED" in [log.event_name for log in world.store.logs]


def test_open_race_on_unique_index_maps_to_409(world: World):
    """동시 열기에서 유일 제약(두 번째 방어선)에 걸리면 409 ACTIVE_FUNDING_EXISTS임."""
    draft = _ready_draft(world)
    original = world.fundings.save

    def conflicting_save(funding):
        if funding.status is FundingStatus.OPEN:
            from app.application.ports import RepositoryConflict

            raise RepositoryConflict("uq_funding_member_active")
        original(funding)

    world.fundings.save = conflicting_save  # type: ignore[method-assign]
    response = world.client.post(
        f"/api/v1/fundings/{draft.funding_id}/open", headers=world.owner(), json={"ruleAcknowledged": True}
    )
    _error(response, 409, "ACTIVE_FUNDING_EXISTS")


def test_policy_store_down_is_503(world: World):
    """설정 저장소를 읽지 못하면 503 SAVE_FAILED."""
    world.policy.fail = True
    _error(world.client.post("/api/v1/fundings", headers=world.owner(), json=CREATE), 503, "SAVE_FAILED")


def test_hidden_receiver_flag_not_touched_on_draft_save(world: World):
    """작성 중 받을 곳을 다시 저장하면 보임 상태로 덮어씀."""
    draft = world.seed_draft()
    world.seed_receiver(draft.funding_id, ReceiverVisibility.HIDDEN, NOW)
    world.client.put(f"/api/v1/fundings/{draft.funding_id}/receiver", headers=world.owner(), json=LINK)
    assert world.store.receivers[draft.funding_id].visibility is ReceiverVisibility.VISIBLE
