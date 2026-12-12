"""어댑터 단위 시험(외부 서비스는 가짜 클라이언트로 대체): 수정 토큰 · 로그 가림 · 암호화 · 정책 설정 · 토큰 생성."""

import logging

import pytest
from botocore.exceptions import ClientError

from app.application.ports import StorageError
from app.infrastructure.config_store_policy_config import ConfigStorePolicyConfig
from app.infrastructure.hmac_edit_token_signer import HmacEditTokenSigner
from app.infrastructure.key_management_cipher import KeyManagementCipher
from app.infrastructure.logging_setup import MaskingFilter, mask_text
from app.infrastructure.secure_token_generator import SecureTokenGenerator
from app.infrastructure.settings import PolicyDefaultSettings
from app.presentation.security import InternalTokenGuard


def test_edit_token_is_deterministic_and_bound_to_report():
    """수정 토큰은 같은 신고 ID에는 같고, 다른 신고 · 다른 비밀값이면 달라 검증에 실패함."""
    signer = HmacEditTokenSigner(b"secret-a")
    token = signer.sign("AAAA-1")
    assert token == signer.sign("aaaa-1") and signer.verify("aaaa-1", token)
    assert (
        not signer.verify("aaaa-2", token)
        and not signer.verify("aaaa-1", token + "x")
        and not signer.verify("aaaa-1", "")
    )
    assert not HmacEditTokenSigner(b"secret-b").verify("aaaa-1", token)


def test_internal_guard_compares_exact_token():
    """내부 토큰 검사기는 정확히 같은 값만 통과시킴."""
    from app.application.models import FundingError

    guard = InternalTokenGuard("abc")
    guard("abc")
    for bad in (None, "", "abd", "abcd"):
        with pytest.raises(FundingError) as error:
            guard(bad)
        assert error.value.status_code == 401


def test_token_generator_is_random_urlsafe_and_long_enough():
    """초대 토큰은 192비트 이상 난수, URL 안전 문자, 64자 이하이며 겹치지 않음."""
    tokens = {SecureTokenGenerator().new_invite_token() for _ in range(200)}
    assert len(tokens) == 200
    sample = next(iter(tokens))
    assert len(sample) >= 22 and len(sample) <= 64 and all(c.isalnum() or c in "-_" for c in sample)


def test_masking_filter_hides_tokens_and_digits(caplog):
    """로그에서 초대 토큰 경로 · 수정 토큰 · 긴 숫자열이 가려짐."""
    assert mask_text("GET /api/v1/invitations/secretToken123/reports 200") == "GET /api/v1/invitations/***/reports 200"
    assert "abc123" not in mask_text("headers x-edit-token: abc123 end")
    assert mask_text("계좌 110123456789 확인") == "계좌 *** 확인"
    record = logging.LogRecord("t", logging.INFO, "f", 1, "path %s", ("/invitations/zzz",), None)
    MaskingFilter().filter(record)
    assert record.getMessage() == "path /invitations/***"
    access = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "f",
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("1.1.1.1:1", "GET", "/api/v1/invitations/tok/reports", "1.1", 200),
        None,
    )
    MaskingFilter().filter(access)
    assert isinstance(access.args, tuple) and len(access.args) == 5  # 구조 유지
    assert "tok" not in access.getMessage() and access.args[4] == 200


class FakeKms:
    """KMS 흉내: 데이터 키를 고정 바이트로 발급하고 암호화된 키 덩어리는 뒤집은 값으로 만듦."""

    def __init__(self):
        self.calls = []
        self.fail = False

    def generate_data_key(self, **kwargs):
        if self.fail:
            raise ClientError({"Error": {"Code": "KMSInternalException", "Message": "x"}}, "GenerateDataKey")
        self.calls.append(("generate", kwargs["KeyId"], kwargs["KeySpec"]))
        key = bytes(range(32))
        return {"Plaintext": key, "CiphertextBlob": key[::-1]}

    def decrypt(self, **kwargs):
        if self.fail:
            raise ClientError({"Error": {"Code": "InvalidCiphertextException", "Message": "x"}}, "Decrypt")
        return {"Plaintext": kwargs["CiphertextBlob"][::-1]}


def test_cipher_round_trip_and_tamper_detection():
    """봉투 암호화: 왕복이 되고 평문이 저장값에 없으며, 변조 · 형식 오류 · KMS 오류는 StorageError."""
    kms = FakeKms()
    cipher = KeyManagementCipher(kms, "alias/test")
    stored = cipher.encrypt('{"account":"110-123-45678"}')
    assert "110-123" not in stored and stored.startswith("v1.") and kms.calls == [("generate", "alias/test", "AES_256")]
    assert cipher.decrypt(stored) == '{"account":"110-123-45678"}'
    assert cipher.encrypt("x") != cipher.encrypt("x")  # nonce가 매번 다름
    head, key, nonce, sealed = stored.split(".")
    for broken in (f"{head}.{key}.{nonce}.{sealed[:-4]}AAAA", "v2.a.b.c", "garbage"):
        with pytest.raises(StorageError):
            cipher.decrypt(broken)
    kms.fail = True
    with pytest.raises(StorageError):
        cipher.encrypt("x")
    with pytest.raises(StorageError):
        cipher.decrypt(stored)


class FakeSsm:
    """SSM 흉내: 경로 아래 매개변수를 한 쪽(page)으로 돌려줌."""

    def __init__(self, values):
        self.values = values
        self.reads = 0
        self.fail = False
        self.paths = []

    def get_paginator(self, name):
        assert name == "get_parameters_by_path"
        outer = self

        class Paginator:
            def paginate(self, Path, Recursive):
                outer.reads += 1
                outer.paths.append(Path)
                if outer.fail:
                    raise ClientError({"Error": {"Code": "InternalServerError", "Message": "x"}}, "GetParametersByPath")
                yield {"Parameters": [{"Name": f"{Path}/{k}", "Value": v} for k, v in outer.values.items()]}

        return Paginator()


SEEDED = {
    "target_min_amount": "50000",
    "target_max_amount": "1000000",
    "amount_check_daily_limit": "150",
    "confirm_floor_amount": "100000",
    "report_edit_limit": "3",
    "job_batch_size": "500",
}


def _policy(ssm, clock):
    return ConfigStorePolicyConfig(
        ssm, "/wishmoa/local/funding/", 60, PolicyDefaultSettings(), monotonic=lambda: clock[0]
    )


def test_policy_reads_seeded_values_applies_defaults_and_caches():
    """정책: 시드된 6개는 설정 저장소 값, 나머지 7개는 대체값. 경로 끝 "/"는 제거하고 캐시 시간 안에는 다시 읽지 않음."""
    ssm, clock = FakeSsm(SEEDED), [0.0]
    policy = _policy(ssm, clock)
    limits = policy.get_limits()
    assert (limits.target_min_amount, limits.report_edit_limit, limits.job_batch_size) == (50_000, 3, 500)
    assert (
        limits.active_funding_limit,
        limits.birthday_interval_days,
        limits.participant_limit,
        limits.correction_days,
        limits.receiver_delete_days,
    ) == (1, 365, 50, 7, 7)
    assert ssm.paths == ["/wishmoa/local/funding"]
    policy.get_limits()
    assert ssm.reads == 1
    clock[0] = 61.0
    ssm.values = {**SEEDED, "participant_limit": "30"}
    assert policy.get_limits().participant_limit == 30 and ssm.reads == 2


def test_policy_draft_retention_days_defaults_to_30_and_can_be_overridden():
    """D-14 G1: 작성 중 보관 기간(draft_retention_days)은 설정 저장소 값, 없으면 대체값 30일."""
    assert _policy(FakeSsm(SEEDED), [0.0]).get_limits().draft_retention_days == 30
    overridden = _policy(FakeSsm({**SEEDED, "draft_retention_days": "14"}), [0.0]).get_limits()
    assert overridden.draft_retention_days == 14


def test_policy_failure_uses_last_cache_or_raises():
    """읽기 실패: 이전 캐시가 있으면 그것을 쓰고, 처음부터 실패하면 StorageError. 필수 키가 없어도 StorageError."""
    ssm, clock = FakeSsm(SEEDED), [0.0]
    policy = _policy(ssm, clock)
    first = policy.get_limits()
    ssm.fail, clock[0] = True, 100.0
    assert policy.get_limits() == first
    with pytest.raises(StorageError):
        _policy(_failing(), [0.0]).get_limits()
    missing = {k: v for k, v in SEEDED.items() if k != "job_batch_size"}
    with pytest.raises(StorageError):
        _policy(FakeSsm(missing), [0.0]).get_limits()


def _failing():
    ssm = FakeSsm(SEEDED)
    ssm.fail = True
    return ssm
