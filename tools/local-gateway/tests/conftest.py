"""시험 공용 준비물: 시험 전용 ES256 키 쌍(메모리에서만 만들고 저장하지 않음)과 요청 만들기."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from local_gateway.gateway import Gateway, GatewayRequest, GatewayResponse, UpstreamCall
from local_gateway.settings import GatewaySettings

MEMBER_ID = "00000000-0000-0000-0001-000000000101"
WEB_ORIGIN = "http://localhost:3000"


def new_key_pair() -> tuple[str, str]:
    """(개인 키 PEM, 공개 키 PEM)."""
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    public = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return private.decode(), public.decode()


@pytest.fixture(scope="session")
def keys() -> tuple[str, str]:
    return new_key_pair()


def make_token(private_pem: str, sub: str | None = MEMBER_ID, expires_in: int = 3600, algorithm: str = "ES256") -> str:
    now = int(time.time())
    claims: dict = {"iat": now, "exp": now + expires_in}
    if sub is not None:
        claims["sub"] = sub
    return jwt.encode(claims, private_pem, algorithm=algorithm)


def make_settings(public_pem: str, **overrides) -> GatewaySettings:
    base = dict(host="127.0.0.1", port=0, upstreams={"member": "http://m", "funding": "http://f", "share": "http://s"},
                public_key_pem=public_pem, cors_allowed_origins=(WEB_ORIGIN,), cors_max_age_seconds=7200,
                rate_limit_enabled=True, upstream_timeout_seconds=1.0, max_body_bytes=1024)
    base.update(overrides)
    return GatewaySettings(**base)


class RecordingUpstream:
    """서비스 호출을 기록하고 정해 둔 응답을 돌려주는 가짜."""

    def __init__(self):
        self.calls: list[UpstreamCall] = []
        self.response = GatewayResponse(200, [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*"),
                                              ("Server", "uvicorn")], b"{}")

    def __call__(self, call: UpstreamCall) -> GatewayResponse:
        self.calls.append(call)
        return self.response


@pytest.fixture
def upstream() -> RecordingUpstream:
    return RecordingUpstream()


@pytest.fixture
def gateway(keys, upstream) -> Gateway:
    return Gateway(make_settings(keys[1]), upstream)


def request(method: str, path: str, headers: dict | None = None, body: bytes = b"", query: str = "",
            client_ip: str = "10.0.0.1") -> GatewayRequest:
    return GatewayRequest(method, path, query, headers or {}, body, client_ip)
