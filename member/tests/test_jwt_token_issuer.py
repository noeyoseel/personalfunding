"""JwtTokenIssuer 테스트. 서명 키는 테스트 안에서 만든 임시 키를 씀."""
from datetime import timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.infrastructure.jwt_token_issuer import JwtTokenIssuer

from .fakes import MEMBER_ID, NOW, FakeClock


@pytest.fixture(scope="module")
def key_pair():
    private = ec.generate_private_key(ec.SECP256R1())
    private_pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()).decode()
    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return private_pem, public_pem


def test_token_is_es256_with_only_sub_iat_exp(key_pair):
    """서명 검증이 되고, sub=회원 ID, 만료는 설정한 초 뒤이며 다른 개인정보 클레임이 없음."""
    private_pem, public_pem = key_pair
    issued = JwtTokenIssuer(private_pem, 604800, FakeClock()).issue(MEMBER_ID)
    claims = jwt.decode(issued.access_token, public_pem, algorithms=["ES256"], options={"verify_exp": False})
    assert set(claims) == {"sub", "iat", "exp"}
    assert claims["sub"] == MEMBER_ID
    assert claims["exp"] - claims["iat"] == 604800
    assert claims["iat"] == int(NOW.timestamp())
    assert (issued.token_type, issued.expires_in) == ("Bearer", 604800)
    assert jwt.get_unverified_header(issued.access_token)["alg"] == "ES256"


def test_expired_token_is_rejected_by_verifier(key_pair):
    private_pem, public_pem = key_pair

    class PastClock:
        def now(self):
            return NOW - timedelta(days=8)

    token = JwtTokenIssuer(private_pem, 604800, PastClock()).issue(MEMBER_ID).access_token
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, public_pem, algorithms=["ES256"])


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_signing_key_fails_fast(blank):
    with pytest.raises(ValueError):
        JwtTokenIssuer(blank, 604800, FakeClock())
