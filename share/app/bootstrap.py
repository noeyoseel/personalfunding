"""share 서비스 조립 지점. 설정 로딩 → 구현체 생성 → 서비스 조립을 이곳에서만 수행함."""
import logging

import boto3
import httpx
from botocore.config import Config

from app.application.models import ApiConfig, PhotoCleanupOptions, PhotoUploadLimits
from app.application.ports import CdnInvalidationPort, ContentSettingsPort
from app.application.services import (
    ClosingCardService,
    MessageService,
    PhotoCleanupService,
    PhotoService,
    PreviewService,
    ShareEventService,
)
from app.container import ShareContainer
from app.infrastructure.clock import SystemClock
from app.infrastructure.cloudfront_invalidator import CloudFrontInvalidator, RecordingCdnInvalidator
from app.infrastructure.content_settings import FileContentSettings, ParameterStoreContentSettings
from app.infrastructure.database import SqlUnitOfWork, create_connection_pool
from app.infrastructure.http_funding_client import HttpFundingClient
from app.infrastructure.internal_http import InternalHttpClient
from app.infrastructure.logging_setup import configure_logging
from app.infrastructure.pillow_image_processor import PillowImageProcessor
from app.infrastructure.postgres_activity_log_repository import PostgresActivityLogRepository
from app.infrastructure.postgres_closing_card_repository import PostgresClosingCardRepository
from app.infrastructure.postgres_photo_repository import PostgresPhotoRepository
from app.infrastructure.s3_photo_storage import S3PhotoStorage
from app.infrastructure.settings import Settings, load_api_settings, load_settings
from app.presentation.security import InternalTokenGuard

INTERNAL_TOKEN_ERROR_CODE = "INTERNAL_TOKEN_INVALID"  # 세 서비스 공통 내부 토큰 오류 코드(API 설계서 X-05)
CONTENT_SOURCE_FILE_ENVS = frozenset({"local", "ci", "test"})  # 이 환경에서는 문구를 파일에서 읽음(운영은 SSM)
ALLOWED_CONTENT_TYPES = frozenset({"image/jpeg", "image/png", "image/heic", "image/webp"})  # API 설계서 허용 형식
SDK_RETRY_ATTEMPTS = 2  # AWS SDK 총 시도 횟수(최초 1회 + 재시도 1회)


def load_api_config() -> ApiConfig:
    """API 진입점 설정(CORS·로그 레벨)을 읽어 application DTO로 변환하고 로그 설정을 적용함."""
    settings = load_api_settings()
    logging.basicConfig(level=settings.log_level)
    configure_logging(settings.log_level)
    origins = [origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()]
    return ApiConfig(cors_allowed_origins=origins, log_level=settings.log_level)


def create_internal_guard(settings: Settings) -> InternalTokenGuard:
    """내부 호출 토큰 검사기를 만듦."""
    return InternalTokenGuard(settings.internal_token.get_secret_value(), INTERNAL_TOKEN_ERROR_CODE)


def _aws_client(settings: Settings, service: str, timeout_seconds: float):  # type: ignore[no-untyped-def]
    """AWS 클라이언트를 만듦. AWS_ENDPOINT_URL이 있으면 로컬 대체 주소를 씀. 시간 제한·재시도는 여기서 정함."""
    config = Config(connect_timeout=timeout_seconds, read_timeout=timeout_seconds,
                    retries={"max_attempts": SDK_RETRY_ATTEMPTS, "mode": "standard"})
    return boto3.client(service, region_name=settings.aws_default_region, endpoint_url=settings.aws_endpoint_url,
                        config=config)


def _content_settings(settings: Settings, clock: SystemClock) -> ContentSettingsPort:
    """환경에 따라 문구 설정 구현을 고름. 로컬·CI는 파일, 그 밖은 Parameter Store."""
    if settings.app_env.lower() in CONTENT_SOURCE_FILE_ENVS:
        return FileContentSettings(settings.content_config_path, settings.photo_cdn_base_url)
    client = _aws_client(settings, "ssm", settings.storage_timeout_seconds)
    return ParameterStoreContentSettings(settings.content_parameter_prefix, settings.photo_cdn_base_url,
                                         settings.content_cache_seconds, clock, lambda: client)


def create_container() -> ShareContainer:
    """설정을 읽어 어댑터를 생성하고 서비스를 조립함.

    예외: 필수 환경변수가 없으면 ValidationError(누락된 환경변수 이름 포함)를 발생시킴.
    """
    settings = load_settings()
    clock = SystemClock()
    unit_of_work = SqlUnitOfWork(create_connection_pool(settings).connection)
    photos = PostgresPhotoRepository(unit_of_work.connection, settings.db_schema)
    cards = PostgresClosingCardRepository(unit_of_work.connection, settings.db_schema)
    activity_log = PostgresActivityLogRepository(unit_of_work.connection, settings.db_schema)

    internal_client = httpx.Client()  # 요청마다 시간 제한을 지정하며, 프로세스 수명 동안 하나를 공유함
    funding_query = HttpFundingClient(InternalHttpClient(
        settings.funding_base_url, settings.internal_token.get_secret_value(),
        settings.internal_timeout_seconds, settings.internal_retry_count, lambda: internal_client))
    s3_client = _aws_client(settings, "s3", settings.storage_timeout_seconds)
    photo_storage = S3PhotoStorage(settings.photo_bucket, settings.photo_cdn_base_url,
                                   settings.storage_timeout_seconds, lambda: s3_client)
    cdn: CdnInvalidationPort
    if settings.aws_endpoint_url:  # 로컬 대체 주소가 있으면 CDN이 없으므로 기록만 하는 구현을 씀
        cdn = RecordingCdnInvalidator()
    else:
        cloudfront = _aws_client(settings, "cloudfront", settings.storage_timeout_seconds)
        cdn = CloudFrontInvalidator(settings.cdn_distribution_id, settings.storage_timeout_seconds,
                                    SDK_RETRY_ATTEMPTS - 1, lambda: cloudfront)
    image_processor = PillowImageProcessor(settings.photo_max_long_edge, settings.photo_jpeg_quality,
                                           settings.photo_process_timeout_seconds, settings.photo_max_pixels,
                                           settings.photo_process_workers)
    content = _content_settings(settings, clock)

    return ShareContainer(
        message_service=MessageService(content),
        share_event_service=ShareEventService(activity_log, clock),
        preview_service=PreviewService(funding_query, content, photo_storage),
        photo_service=PhotoService(image_processor, photo_storage, photos, clock),
        closing_card_service=ClosingCardService(content, funding_query, photos, cards, photo_storage, activity_log,
                                                unit_of_work, clock),
        photo_cleanup_service=PhotoCleanupService(photos, cards, funding_query, photo_storage, cdn, unit_of_work,
                                                  clock),
        internal_guard=create_internal_guard(settings),
        cleanup_options=PhotoCleanupOptions(settings.cleanup_batch_size, settings.cleanup_grace_hours),
        upload_limits=PhotoUploadLimits(settings.photo_max_bytes, ALLOWED_CONTENT_TYPES),
    )
