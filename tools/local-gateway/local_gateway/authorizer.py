"""JWT 인가자(Lambda 인가자의 로컬 대응). 서명 · 만료만 확인하고 sub(회원 ID)를 돌려줌.

운영 Lambda와 같은 검증 함수를 쓰는 것이 목적이라 이 파일은 HTTP를 모름. ES256 외 알고리즘은 거절함(ADR-015).
"""
import jwt

ALGORITHM = "ES256"
BEARER_PREFIX = "bearer "


class Unauthorized(Exception):
    """토큰이 없거나 서명 · 만료 · 형식이 맞지 않음. 사유는 로그에도 남기지 않음(토큰 노출 방지)."""


def extract_bearer(authorization: str | None) -> str:
    """Authorization 헤더에서 토큰 문자열을 꺼냄. 형식이 다르면 Unauthorized."""
    if not authorization or not authorization.lower().startswith(BEARER_PREFIX):
        raise Unauthorized()
    token = authorization[len(BEARER_PREFIX):].strip()
    if not token:
        raise Unauthorized()
    return token


def authorize(authorization: str | None, public_key_pem: str) -> str:
    """Bearer JWT를 검증하고 sub를 돌려줌. 서명 · 만료(exp 필수) · sub 중 하나라도 어긋나면 Unauthorized."""
    token = extract_bearer(authorization)
    try:
        claims = jwt.decode(token, public_key_pem, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError as error:
        raise Unauthorized() from error
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise Unauthorized()
    return subject
