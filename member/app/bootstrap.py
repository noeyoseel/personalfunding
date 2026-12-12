"""member 서비스 조립 지점. 설정 로딩 → 구현체 생성 → 서비스 조립을 이곳에서만 수행함."""
import logging

import httpx

from app.application.models import ApiConfig, DeletionRetryOptions
from app.application.services import AuthService, DeletionRetryService, WithdrawalService
from app.container import MemberContainer
from app.infrastructure.clock import SystemClock
from app.infrastructure.database import SqlUnitOfWork, create_connection_pool
from app.infrastructure.http_funding_client import HttpFundingClient
from app.infrastructure.internal_http import InternalHttpClient
from app.infrastructure.jwt_token_issuer import JwtTokenIssuer
from app.infrastructure.kakao_oauth_gateway import KakaoOAuthGateway
from app.infrastructure.logging_setup import configure_logging
from app.infrastructure.postgres_member_repository import PostgresMemberRepository
from app.infrastructure.postgres_pending_deletion_repository import PostgresPendingDeletionRepository
from app.infrastructure.settings import Settings, load_api_settings, load_settings
from app.presentation.security import InternalTokenGuard, RedirectUriAllowList

INTERNAL_TOKEN_ERROR_CODE = "INTERNAL_TOKEN_INVALID"  # 세 서비스 공통 내부 토큰 오류 코드(API 설계서 X-05)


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


def create_container() -> MemberContainer:
    """설정을 읽어 어댑터를 생성하고 서비스를 조립함.

    예외: 필수 환경변수가 없으면 ValidationError(누락된 환경변수 이름 포함),
          JWT_SIGNING_KEY가 비어 있으면 ValueError를 발생시킴.
    """
    settings = load_settings()
    clock = SystemClock()
    unit_of_work = SqlUnitOfWork(create_connection_pool(settings).connection)
    members = PostgresMemberRepository(unit_of_work.connection, settings.db_schema)
    pending_deletions = PostgresPendingDeletionRepository(unit_of_work.connection, settings.db_schema)

    internal_client = httpx.Client()  # 요청마다 시간 제한을 지정하며, 프로세스 수명 동안 하나를 공유함
    funding_client = HttpFundingClient(InternalHttpClient(
        settings.funding_base_url, settings.internal_token.get_secret_value(),
        settings.internal_timeout_seconds, settings.internal_retry_count, lambda: internal_client))
    kakao_auth = KakaoOAuthGateway(
        settings.kakao_rest_api_key.get_secret_value(), settings.kakao_client_secret.get_secret_value(),
        settings.kakao_admin_key.get_secret_value(), settings.kakao_auth_base_url, settings.kakao_api_base_url,
        settings.kakao_timeout_seconds, settings.kakao_retry_count, lambda: internal_client)
    token_issuer = JwtTokenIssuer(settings.jwt_signing_key.get_secret_value(), settings.jwt_expires_seconds, clock)

    redirect_uris = [uri.strip() for uri in settings.allowed_redirect_uris.split(",") if uri.strip()]
    return MemberContainer(
        auth_service=AuthService(kakao_auth, members, token_issuer, funding_client, clock),
        withdrawal_service=WithdrawalService(members, pending_deletions, funding_client, kakao_auth,
                                             unit_of_work, clock),
        deletion_retry_service=DeletionRetryService(pending_deletions, funding_client, unit_of_work, clock),
        internal_guard=create_internal_guard(settings),
        redirect_policy=RedirectUriAllowList(redirect_uris),
        retry_options=DeletionRetryOptions(settings.deletion_retry_batch_size, settings.deletion_alert_threshold),
    )
