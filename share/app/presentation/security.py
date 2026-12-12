"""인증·접근 제어 의존성. Gateway가 넣은 회원 ID 헤더와 내부 호출 토큰을 확인함."""
import hmac
import uuid

from fastapi import Header

from app.application.models import ShareError


def current_member_id(x_member_id: str | None = Header(default=None)) -> str:
    """Gateway가 JWT 검증 뒤 넣은 X-Member-Id 헤더에서 회원 ID를 꺼냄.

    예외: 헤더가 없거나 UUID 형식이 아니면 ShareError("UNAUTHORIZED", 401)임.
    """
    if x_member_id is not None:
        try:
            return str(uuid.UUID(x_member_id))
        except ValueError:
            pass
    raise ShareError("UNAUTHORIZED", "다시 로그인해 주세요", 401)


class InternalTokenGuard:
    """내부 경로의 X-Internal-Token을 상수 시간으로 비교함. 기대 값이 비어 있으면 모든 요청을 거절함."""

    def __init__(self, expected_token: str, error_code: str):
        self.expected_token, self.error_code = expected_token, error_code

    def verify(self, x_internal_token: str | None) -> None:
        """토큰이 맞지 않으면 ShareError(error_code, 401)를 발생시킴."""
        expected = self.expected_token.encode()
        given = (x_internal_token or "").encode()
        if not expected or not hmac.compare_digest(expected, given):
            raise ShareError(self.error_code, "내부 호출 토큰이 올바르지 않음", 401)
