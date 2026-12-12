"""member 서비스 조립 결과 묶음. 서비스와 진입점 보조 객체를 한 곳에 모아 presentation에 전달함."""
from dataclasses import dataclass

from app.application.models import DeletionRetryOptions
from app.application.services import AuthService, DeletionRetryService, WithdrawalService
from app.presentation.security import InternalTokenGuard, RedirectUriAllowList


@dataclass(frozen=True)
class MemberContainer:
    """bootstrap이 만든 서비스·보조 객체 묶음."""

    auth_service: AuthService
    withdrawal_service: WithdrawalService
    deletion_retry_service: DeletionRetryService
    internal_guard: InternalTokenGuard
    redirect_policy: RedirectUriAllowList
    retry_options: DeletionRetryOptions
