"""프록시 설정. 값은 모두 환경변수에서 읽고, 기본값은 로컬 개발용 포트뿐임(비밀값 없음)."""
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

SERVICE_NAMES = ("member", "funding", "share")
DEFAULT_SERVICE_PORTS = {"member": 8081, "funding": 8082, "share": 8083}  # dev-plan 10-2 포트
DEFAULT_GATEWAY_PORT = 8080  # GATEWAY_PORT
DEFAULT_GATEWAY_HOST = "127.0.0.1"  # 로컬 PC 밖에서 못 들어오게 기본은 루프백만 엶
DEFAULT_CORS_MAX_AGE_SECONDS = 7200  # HighLevel 8.1.1: Max-Age 7200초
DEFAULT_UPSTREAM_TIMEOUT_SECONDS = 15.0
DEFAULT_MAX_BODY_BYTES = 12 * 1024 * 1024  # 사진 10MB + 멀티파트 여유. 실제 한도(413)는 share가 판단함


class SettingsError(ValueError):
    """프록시를 띄울 수 없는 설정 오류. 메시지에는 변수 이름만 담고 값은 담지 않음."""


@dataclass(frozen=True)
class GatewaySettings:
    """프록시 실행 설정."""

    host: str
    port: int
    upstreams: Mapping[str, str]  # 서비스 이름 -> 기준 주소
    public_key_pem: str  # JWT 검증용 공개 키(서명 키는 member만 가짐)
    cors_allowed_origins: tuple[str, ...]
    cors_max_age_seconds: int
    rate_limit_enabled: bool
    upstream_timeout_seconds: float
    max_body_bytes: int

    @staticmethod
    def from_env(environ: Mapping[str, str] | None = None) -> "GatewaySettings":
        """환경변수에서 설정을 만듦. 공개 키 파일(JWT_VERIFY_KEY_PATH)이 없으면 SettingsError."""
        env = os.environ if environ is None else environ
        key_path = env.get("JWT_VERIFY_KEY_PATH", "").strip()
        if not key_path:
            raise SettingsError("JWT_VERIFY_KEY_PATH가 비어 있음(JWT 검증용 공개 키 PEM 파일 경로)")
        key_file = Path(key_path)
        if not key_file.is_file():
            raise SettingsError("JWT_VERIFY_KEY_PATH가 가리키는 파일이 없음")
        upstreams = {
            name: env.get(f"{name.upper()}_BASE_URL", "").strip()
            or f"http://127.0.0.1:{env.get(f'{name.upper()}_PORT', DEFAULT_SERVICE_PORTS[name])}"
            for name in SERVICE_NAMES
        }
        origins = tuple(o.strip() for o in env.get("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip())
        return GatewaySettings(
            host=env.get("GATEWAY_HOST", DEFAULT_GATEWAY_HOST),
            port=int(env.get("GATEWAY_PORT", DEFAULT_GATEWAY_PORT)),
            upstreams=upstreams,
            public_key_pem=key_file.read_text(encoding="utf-8"),
            cors_allowed_origins=origins,
            cors_max_age_seconds=int(env.get("CORS_MAX_AGE_SECONDS", DEFAULT_CORS_MAX_AGE_SECONDS)),
            rate_limit_enabled=env.get("GATEWAY_RATE_LIMIT_ENABLED", "true").strip().lower() != "false",
            upstream_timeout_seconds=float(env.get("GATEWAY_UPSTREAM_TIMEOUT_SECONDS", DEFAULT_UPSTREAM_TIMEOUT_SECONDS)),
            max_body_bytes=int(env.get("GATEWAY_MAX_BODY_BYTES", DEFAULT_MAX_BODY_BYTES)),
        )
