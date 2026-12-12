"""자체 토큰(JWT, ES256) 발급 어댑터."""
from datetime import timedelta

import jwt

from app.application.ports import ClockPort, TokenIssuerPort
from app.domain.member import IssuedToken

TOKEN_TYPE = "Bearer"
ALGORITHM = "ES256"  # 인가자가 서명 권한을 갖지 않도록 비대칭 서명을 씀(ADR-015)


class JwtTokenIssuer(TokenIssuerPort):
    """TokenIssuerPort를 ES256 JWT로 구현함. sub=회원 ID만 담고 갱신 토큰은 만들지 않음."""

    def __init__(self, signing_key: str, expires_seconds: int, clock: ClockPort):
        if not signing_key.strip():
            raise ValueError("JWT_SIGNING_KEY가 비어 있음")
        self.signing_key, self.expires_seconds, self.clock = signing_key, expires_seconds, clock

    def issue(self, member_id: str) -> IssuedToken:
        """회원 ID로 만료 시각이 정해진 토큰을 만듦. 닉네임·카카오 회원 번호는 넣지 않음."""
        issued_at = self.clock.now()
        payload = {"sub": member_id, "iat": issued_at, "exp": issued_at + timedelta(seconds=self.expires_seconds)}
        token = jwt.encode(payload, self.signing_key, algorithm=ALGORITHM)
        return IssuedToken(access_token=token, token_type=TOKEN_TYPE, expires_in=self.expires_seconds)
