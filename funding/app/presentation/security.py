"""요청 인증: 주인공 식별(X-Member-Id), 서비스 간 내부 토큰(X-Internal-Token), 운영자 식별(X-Operator-Id).

주인공 식별 헤더는 Gateway의 인가자가 검증한 뒤 붙여 주는 값이며, 이 서비스는 UUID 형식만 확인함.
"""

import hmac

from fastapi import Header

from app.application.models import FundingError
from app.domain.funding_rules import is_valid_uuid


def current_member_id(x_member_id: str | None = Header(default=None)) -> str:
    """X-Member-Id를 읽어 회원 ID를 반환함. 없거나 UUID가 아니면 401 UNAUTHORIZED."""
    if x_member_id is None or not is_valid_uuid(x_member_id):
        raise FundingError("UNAUTHORIZED")
    return x_member_id


def operator_id(x_operator_id: str | None = Header(default=None)) -> str:
    """X-Operator-Id를 읽어 운영자 ID를 반환함. 없거나 비면 401 UNAUTHORIZED."""
    if x_operator_id is None or not x_operator_id.strip():
        raise FundingError("UNAUTHORIZED")
    return x_operator_id.strip()


class InternalTokenGuard:
    """내부 호출 토큰 검사기. 토큰은 환경변수로 주입된 비밀값이며 상수 시간으로 비교함."""

    def __init__(self, expected_token: str):
        self._expected = expected_token.encode("utf-8")

    def __call__(self, x_internal_token: str | None = Header(default=None)) -> None:
        """토큰이 맞지 않으면 401 INTERNAL_TOKEN_INVALID."""
        given = (x_internal_token or "").encode("utf-8")
        if not hmac.compare_digest(given, self._expected):
            raise FundingError("INTERNAL_TOKEN_INVALID")
