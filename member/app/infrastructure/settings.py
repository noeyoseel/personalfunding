"""member 서비스 환경변수 설정 로더.

실제 값은 루트 .env(Git 제외)에서 주입함. 이 파일에는 이름과 타입만 정의함.
"""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    """API 진입점 설정. 백킹서비스 연결 정보 없이도 /health가 동작하도록 Settings와 분리함."""

    model_config = SettingsConfigDict(extra="ignore")

    cors_allowed_origins: str = ""  # CORS_ALLOWED_ORIGINS, 쉼표 구분 Origin 목록
    log_level: str = "INFO"  # LOG_LEVEL


class Settings(BaseSettings):
    """백킹서비스·외부 연동 설정. 필수 값이 없으면 조립 시 ValidationError로 누락을 알림."""

    model_config = SettingsConfigDict(extra="ignore")

    # 공통
    service_name: str  # SERVICE_NAME
    app_env: str  # APP_ENV
    internal_token: SecretStr  # INTERNAL_TOKEN

    # DB(PostgreSQL, 서비스별 계정과 스키마)
    db_dsn: SecretStr  # DB_DSN
    db_schema: str  # DB_SCHEMA
    db_pool_min_size: int = 1  # DB_POOL_MIN_SIZE, Pod당 연결 하한
    db_pool_max_size: int = 5  # DB_POOL_MAX_SIZE, Pod당 연결 상한(HighLevel 6.1.1.1)
    db_pool_timeout_seconds: float = 2.0  # DB_POOL_TIMEOUT_SECONDS, 연결 대기 상한

    # EXT-01 카카오 로그인
    kakao_rest_api_key: SecretStr  # KAKAO_REST_API_KEY
    kakao_client_secret: SecretStr  # KAKAO_CLIENT_SECRET
    kakao_admin_key: SecretStr  # KAKAO_ADMIN_KEY
    kakao_auth_base_url: str  # KAKAO_AUTH_BASE_URL
    kakao_api_base_url: str  # KAKAO_API_BASE_URL
    allowed_redirect_uris: str  # ALLOWED_REDIRECT_URIS, 쉼표 구분
    kakao_timeout_seconds: float  # KAKAO_TIMEOUT_SECONDS
    kakao_retry_count: int  # KAKAO_RETRY_COUNT

    # 토큰 발급
    jwt_signing_key: SecretStr  # JWT_SIGNING_KEY, ES256 개인 키 PEM
    jwt_expires_seconds: int  # JWT_EXPIRES_SECONDS

    # funding 내부 호출
    funding_base_url: str  # FUNDING_BASE_URL
    internal_timeout_seconds: float  # INTERNAL_TIMEOUT_SECONDS
    internal_retry_count: int  # INTERNAL_RETRY_COUNT

    # 탈퇴 삭제 재요청
    deletion_retry_batch_size: int  # DELETION_RETRY_BATCH_SIZE
    deletion_alert_threshold: int  # DELETION_ALERT_THRESHOLD


def load_api_settings() -> ApiSettings:
    """API 진입점 설정을 환경변수에서 읽어 반환함."""
    return ApiSettings()


def load_settings() -> Settings:
    """백킹서비스·외부 연동 설정을 환경변수에서 읽어 반환함.

    예외: 필수 환경변수가 없으면 pydantic ValidationError를 발생시킴.
    """
    return Settings()  # type: ignore[call-arg]  # 필수 값은 환경변수에서 채워짐
