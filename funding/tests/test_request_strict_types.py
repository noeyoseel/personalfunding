"""요청 본문의 숫자 · 불리언 칸이 명세의 integer · boolean 그대로만 받아들여지는지 확인함(API 시험 F-01)."""

import pytest
from pydantic import ValidationError

from app.application.models import (
    AmountCheckRequest,
    CorrectionCreateRequest,
    FundingOpenRequest,
    GiftUpdateRequest,
    ManualDepositCreateRequest,
    ReceiverUpdateRequest,
    ReportCreateRequest,
    ReportUpdateRequest,
    TargetUpdateRequest,
)
from tests.fakes import World

REPORT_ID = "33333333-3333-4333-8333-333333333333"
GIFT = {"name": "에어팟", "price": 100000, "shopUrl": "https://shop.example.com/p/1"}

# (요청 모델, 올바른 본문, 숫자 · 불리언 칸 이름)
CASES = [
    (GiftUpdateRequest, GIFT, "price"),
    (TargetUpdateRequest, {"targetAmount": 100000, "expectedFriendCount": 5}, "targetAmount"),
    (TargetUpdateRequest, {"targetAmount": 100000, "expectedFriendCount": 5}, "expectedFriendCount"),
    (CorrectionCreateRequest, {"type": "AMOUNT_FIX", "amount": 5000}, "amount"),
    (ManualDepositCreateRequest, {"nickname": "민수", "amount": 5000}, "amount"),
    (AmountCheckRequest, {"amount": 5000, "method": "CUSTOM"}, "amount"),
    (ReportCreateRequest, {"reportId": REPORT_ID, "nickname": "민수", "amount": 5000}, "amount"),
    (ReportUpdateRequest, {"nickname": "민수", "amount": 5000}, "amount"),
    (FundingOpenRequest, {"ruleAcknowledged": True}, "ruleAcknowledged"),
    (ReceiverUpdateRequest, {"type": "TRANSFER_LINK", "transferLink": "https://t.example.com/a", "ownerConfirmed": True},
     "ownerConfirmed"),
]
NULLABLE = {(TargetUpdateRequest, "expectedFriendCount"), (CorrectionCreateRequest, "amount"),
            (ReceiverUpdateRequest, "ownerConfirmed")}
BAD_VALUES = ["5000", "1", "true", 1.0, 1.5, None, [], {}]


@pytest.mark.parametrize("model,body,field", CASES)
def test_valid_body_is_accepted(model, body, field):
    assert model.model_validate(body) is not None


@pytest.mark.parametrize("model,body,field", CASES)
@pytest.mark.parametrize("bad", BAD_VALUES)
def test_wrong_type_is_rejected(model, body, field, bad):
    if bad is None and (model, field) in NULLABLE:
        pytest.skip("비워도 되는 칸")
    with pytest.raises(ValidationError):
        model.model_validate({**body, field: bad})


@pytest.mark.parametrize("model,body,field", [c for c in CASES if not isinstance(c[1][c[2]], bool)])
def test_boolean_is_not_accepted_as_integer(model, body, field):
    with pytest.raises(ValidationError):
        model.model_validate({**body, field: True})


def test_gift_api_rejects_string_and_boolean_price(world: World):
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/gift"
    for bad in ("50000", True):
        response = world.client.patch(url, headers=world.owner(), json={**GIFT, "price": bad})
        assert response.status_code == 422 and response.json()["code"] == "VALIDATION_FAILED"
    assert world.client.patch(url, headers=world.owner(), json=GIFT).status_code == 200


def test_target_api_rejects_string_and_boolean_amount(world: World):
    draft = world.seed_draft()
    url = f"/api/v1/fundings/{draft.funding_id}/target"
    for bad in ("100000", True):
        response = world.client.patch(url, headers=world.owner(), json={"targetAmount": bad})
        assert response.status_code == 422 and response.json()["code"] == "VALIDATION_FAILED"
