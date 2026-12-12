"""funding 서비스 조립 지점. 설정 로딩 → 구현체 생성 → 서비스 조립을 이곳에서만 수행함."""

import boto3

from app.application.correction_service import CorrectionService
from app.application.funding_job_service import FundingJobService
from app.application.funding_query_service import FundingQueryService
from app.application.funding_retention_service import FundingRetentionService
from app.application.funding_service import FundingService
from app.application.funding_services import FundingServices
from app.application.invitation_service import InvitationService
from app.application.models import ApiConfig
from app.application.participation_service import ParticipationService
from app.application.receiver_service import ReceiverService
from app.domain.model import LinkSettings
from app.infrastructure.config_store_policy_config import ConfigStorePolicyConfig
from app.infrastructure.hmac_edit_token_signer import HmacEditTokenSigner
from app.infrastructure.key_management_cipher import KeyManagementCipher
from app.infrastructure.logging_setup import configure_logging
from app.infrastructure.secure_token_generator import SecureTokenGenerator
from app.infrastructure.settings import (
    load_api_settings,
    load_policy_defaults,
    load_pool_settings,
    load_settings,
)
from app.infrastructure.sql_activity_log_repository import SqlActivityLogRepository
from app.infrastructure.sql_funding_repository import SqlFundingRepository
from app.infrastructure.sql_receiver_repository import SqlReceiverRepository
from app.infrastructure.sql_report_repository import SqlReportRepository
from app.infrastructure.sql_unit_of_work import SqlUnitOfWork, create_pool
from app.infrastructure.system_clock import SystemClock
from app.presentation.security import InternalTokenGuard


def load_api_config() -> ApiConfig:
    """API 진입점 설정(CORS · 로그 수준)을 읽어 application DTO로 변환함."""
    settings = load_api_settings()
    configure_logging(settings.log_level)  # 로그 수준과 토큰 가림 필터는 기동 때 한 번 적용함
    origins = [origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()]
    return ApiConfig(cors_allowed_origins=origins, log_level=settings.log_level)


def create_internal_guard() -> InternalTokenGuard:
    """내부 호출 토큰 검사기를 만듦. 예외: INTERNAL_TOKEN 등 필수 환경변수가 없으면 ValidationError."""
    return InternalTokenGuard(load_settings().internal_token.get_secret_value())


def create_services() -> FundingServices:
    """포트 구현체를 만들어 서비스 8개를 조립함. 예외: 필수 환경변수가 없으면 ValidationError."""
    settings = load_settings()
    pool_settings = load_pool_settings()
    pool = create_pool(
        settings.db_dsn.get_secret_value(),
        settings.db_schema,
        pool_settings.min_size,
        pool_settings.max_size,
        pool_settings.timeout_seconds,
    )
    aws = {"region_name": settings.aws_default_region, "endpoint_url": settings.aws_endpoint_url}
    uow = SqlUnitOfWork(pool)
    fundings = SqlFundingRepository()
    reports = SqlReportRepository()
    receivers = SqlReceiverRepository()
    activity = SqlActivityLogRepository()
    policy = ConfigStorePolicyConfig(
        boto3.client("ssm", **aws),
        settings.policy_parameter_prefix,
        settings.policy_cache_seconds,
        load_policy_defaults(),
    )
    cipher = KeyManagementCipher(boto3.client("kms", **aws), settings.kms_key_id)
    edit_tokens = HmacEditTokenSigner(settings.edit_token_secret.get_secret_value().encode("utf-8"))
    tokens = SecureTokenGenerator()
    clock = SystemClock()
    links = LinkSettings(settings.invite_base_url, settings.photo_base_url)
    return FundingServices(
        funding=FundingService(uow, fundings, receivers, activity, policy, tokens, clock, links),
        query=FundingQueryService(uow, fundings, reports, receivers, policy, clock, links),
        invitation=InvitationService(uow, fundings, activity, policy, clock, links),
        participation=ParticipationService(uow, fundings, reports, receivers, activity, policy, edit_tokens, clock),
        correction=CorrectionService(uow, fundings, reports, receivers, activity, policy, clock),
        receiver=ReceiverService(uow, fundings, receivers, cipher, activity, policy, clock),
        job=FundingJobService(uow, fundings, receivers, activity, policy, clock),
        retention=FundingRetentionService(uow, fundings, reports, receivers, activity, policy, clock),
    )
