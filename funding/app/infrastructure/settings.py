"""funding 서비스 환경변수 설정 로더.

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

    # EXT-03 KMS, EXT-06 SSM, 로컬 대체 주소
    aws_default_region: str  # AWS_DEFAULT_REGION
    aws_endpoint_url: str | None = None  # AWS_ENDPOINT_URL, 비우면 실제 AWS
    kms_key_id: str  # KMS_KEY_ID
    policy_parameter_prefix: str  # POLICY_PARAMETER_PREFIX
    policy_cache_seconds: int  # POLICY_CACHE_SECONDS

    # 신고 수정 토큰
    edit_token_secret: SecretStr  # EDIT_TOKEN_SECRET

    # EXT-05 주소 접두
    invite_base_url: str  # INVITE_BASE_URL
    photo_base_url: str  # PHOTO_BASE_URL


def load_api_settings() -> ApiSettings:
    """API 진입점 설정을 환경변수에서 읽어 반환함."""
    return ApiSettings()


def load_settings() -> Settings:
    """백킹서비스·외부 연동 설정을 환경변수에서 읽어 반환함.

    예외: 필수 환경변수가 없으면 pydantic ValidationError를 발생시킴.
    """
    return Settings()  # type: ignore[call-arg]  # 필수 값은 환경변수에서 채워짐


class PolicyDefaultSettings(BaseSettings):
    """설정 저장소에 값이 없는 정책 키의 대체값. 환경변수 POLICY_DEFAULT_*로 바꿀 수 있음.

    설계 문서에 값이 확정된 키(최소 · 상한 금액 등 6개)는 설정 저장소가 값을 갖고 있어야 하며 대체값을 두지 않음.
    기본값은 설계 문서의 값이며, 보관 기간(report_retention_days)은
    "종료 뒤 1년 이내"라는 문장만 있어 담당자 확정이 필요함.
    """

    model_config = SettingsConfigDict(extra="ignore", env_prefix="POLICY_DEFAULT_")

    active_funding_limit: int = 1  # 회원별 진행 중 펀딩 수
    birthday_interval_days: int = 365  # 마지막 생일 펀딩 개설 뒤 기간
    birthday_max_days: int = 30  # 생일 날짜 허용 최대 일수
    participant_limit: int = 50  # 펀딩당 친구 신고 수 상한
    correction_days: int = 7  # 종료 뒤 정정 기간
    receiver_delete_days: int = 7  # 종료 · 멈춤 뒤 받을 곳 삭제 기한
    report_retention_days: int = 365  # 종료 뒤 신고 보관 기간(확정 필요)
    draft_retention_days: int = 30  # 작성 중 펀딩을 마지막 수정 뒤 통째로 지우기까지의 일수(D-14 G1)


class DatabasePoolSettings(BaseSettings):
    """DB 연결 풀 설정. 환경변수 DB_POOL_*로 바꿀 수 있음."""

    model_config = SettingsConfigDict(extra="ignore", env_prefix="DB_POOL_")

    min_size: int = 1
    max_size: int = 10
    timeout_seconds: float = 5.0  # 연결을 못 얻을 때 기다리는 시간


def load_policy_defaults() -> PolicyDefaultSettings:
    """정책 대체값을 환경변수에서 읽어 반환함."""
    return PolicyDefaultSettings()


def load_pool_settings() -> DatabasePoolSettings:
    """DB 연결 풀 설정을 환경변수에서 읽어 반환함."""
    return DatabasePoolSettings()
