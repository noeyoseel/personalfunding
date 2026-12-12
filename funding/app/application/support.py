"""서비스 공통 도구: 도메인 규칙 위반 변환, 주소 만들기, 처리 기준 요약, 측정 기록 만들기."""

import functools
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import ParamSpec, TypeVar

from app.application.models import ActivityLogEntry, FundingError, RulesSummary
from app.domain import funding_rules
from app.domain.model import AppliedRule, Funding, LinkSettings, RuleViolation

P = ParamSpec("P")
R = TypeVar("R")


def translate_violations(func: Callable[P, R]) -> Callable[P, R]:
    """서비스 메서드가 올린 RuleViolation을 FundingError로 바꾸는 데코레이터."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return func(*args, **kwargs)
        except RuleViolation as violation:
            raise FundingError.from_violation(violation) from violation

    return wrapper


def invite_url(links: LinkSettings, invite_token: str) -> str:
    """초대 링크 주소를 만듦(접두 + 토큰)."""
    return f"{links.invite_base_url.rstrip('/')}/{invite_token}"


PHOTO_PATH_TEMPLATE = "photos/{photo_key}.jpg"  # share가 사진을 저장하는 경로 규칙(share photo_rules.storage_path_for)과 같아야 함


def photo_url(links: LinkSettings, photo_key: str | None) -> str | None:
    """사진 키로 사진 주소를 만듦(CDN 주소 + photos/{키}.jpg). 키가 없으면 None."""
    if photo_key is None:
        return None
    return f"{links.photo_base_url.rstrip('/')}/{PHOTO_PATH_TEMPLATE.format(photo_key=photo_key)}"


def require_uuid(value: str, code: str) -> str:
    """UUID 형식이 아니면 code 오류를 올림. 잘못된 ID가 저장소 오류로 번지는 것을 막음."""
    if not funding_rules.is_valid_uuid(value):
        raise FundingError(code)
    return value


def rules_summary(funding: Funding, applied: AppliedRule | None) -> RulesSummary:
    """처리 기준 요약을 만듦. 사전조건: 열린 적이 있는 펀딩(기준이 있음)."""
    assert funding.rules is not None
    return RulesSummary(
        shortfall_rule=funding.rules.shortfall_rule, surplus_rule=funding.rules.surplus_rule, applied_rule=applied
    )


def log_entry(
    now: datetime,
    event_name: str,
    funding_id: str | None = None,
    step: str | None = None,
    choice: str | None = None,
    amount: Decimal | None = None,
) -> ActivityLogEntry:
    """측정 기록 한 줄을 만듦. 이름 · 연락처 · 계좌 · 링크 · 토큰을 넣지 않음."""
    return ActivityLogEntry(event_name, now, funding_id, step, choice, amount)
