import pytest

from local_gateway.authorizer import Unauthorized, authorize
from tests.conftest import MEMBER_ID, make_token, new_key_pair


def bearer(token: str) -> str:
    return f"Bearer {token}"


def test_valid_token_returns_subject(keys):
    assert authorize(bearer(make_token(keys[0])), keys[1]) == MEMBER_ID


@pytest.mark.parametrize("header", [None, "", "Bearer", "Bearer   ", "Basic abc", "abc"])
def test_missing_or_malformed_header_is_rejected(keys, header):
    with pytest.raises(Unauthorized):
        authorize(header, keys[1])


def test_expired_token_is_rejected(keys):
    with pytest.raises(Unauthorized):
        authorize(bearer(make_token(keys[0], expires_in=-10)), keys[1])


def test_token_signed_by_other_key_is_rejected(keys):
    other_private, _ = new_key_pair()
    with pytest.raises(Unauthorized):
        authorize(bearer(make_token(other_private)), keys[1])


def test_token_without_subject_is_rejected(keys):
    with pytest.raises(Unauthorized):
        authorize(bearer(make_token(keys[0], sub=None)), keys[1])


def test_symmetric_algorithm_is_rejected(keys):
    """공개 키를 HS256 비밀값으로 쓰는 알고리즘 혼동 공격을 막음(ES256만 허용)."""
    import jwt

    forged = jwt.encode({"sub": MEMBER_ID, "exp": 4_000_000_000}, "x" * 64, algorithm="HS256")
    with pytest.raises(Unauthorized):
        authorize(bearer(forged), keys[1])


def test_unsigned_token_is_rejected(keys):
    import jwt

    forged = jwt.encode({"sub": MEMBER_ID, "exp": 4_000_000_000}, None, algorithm="none")
    with pytest.raises(Unauthorized):
        authorize(bearer(forged), keys[1])


def test_bearer_scheme_is_case_insensitive(keys):
    assert authorize(f"bearer {make_token(keys[0])}", keys[1]) == MEMBER_ID
