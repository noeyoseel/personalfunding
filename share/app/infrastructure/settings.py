"""share 서비스 환경변수 설정 로더.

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

    # AWS(S3·CloudFront·SSM), 로컬 대체 주소
    aws_default_region: str  # AWS_DEFAULT_REGION
    aws_endpoint_url: str | None = None  # AWS_ENDPOINT_URL, 비우면 실제 AWS
    photo_bucket: str  # PHOTO_BUCKET
    photo_cdn_base_url: str  # PHOTO_CDN_BASE_URL
    cdn_distribution_id: str  # CDN_DISTRIBUTION_ID
    storage_timeout_seconds: float  # STORAGE_TIMEOUT_SECONDS

    # 문구 설정
    content_parameter_prefix: str  # CONTENT_PARAMETER_PREFIX
    content_cache_seconds: int  # CONTENT_CACHE_SECONDS
    content_config_path: str  # CONTENT_CONFIG_PATH

    # 사진 처리 한도
    photo_max_bytes: int  # PHOTO_MAX_BYTES
    photo_max_long_edge: int  # PHOTO_MAX_LONG_EDGE
    photo_jpeg_quality: int  # PHOTO_JPEG_QUALITY
    photo_process_timeout_seconds: float  # PHOTO_PROCESS_TIMEOUT_SECONDS
    photo_max_pixels: int = 40_000_000  # PHOTO_MAX_PIXELS, 이보다 큰 사진은 처리하지 않음(4천만 화소, HighLevel 6.3.1)
    photo_process_workers: int = 2  # PHOTO_PROCESS_WORKERS, Pod당 동시 처리 건수

    # funding 내부 호출
    funding_base_url: str  # FUNDING_BASE_URL
    internal_timeout_seconds: float  # INTERNAL_TIMEOUT_SECONDS
    internal_retry_count: int  # INTERNAL_RETRY_COUNT

    # 사진 정리 주기 작업
    cleanup_batch_size: int  # CLEANUP_BATCH_SIZE
    cleanup_grace_hours: int  # CLEANUP_GRACE_HOURS


def load_api_settings() -> ApiSettings:
    """API 진입점 설정을 환경변수에서 읽어 반환함."""
    return ApiSettings()


def load_settings() -> Settings:
    """백킹서비스·외부 연동 설정을 환경변수에서 읽어 반환함.

    예외: 필수 환경변수가 없으면 pydantic ValidationError를 발생시킴.
    """
    return Settings()  # type: ignore[call-arg]  # 필수 값은 환경변수에서 채워짐
