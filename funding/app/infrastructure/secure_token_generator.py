"""초대 토큰 생성 어댑터: 암호학적으로 안전한 난수를 URL에 쓸 수 있는 문자열로 만듦."""

import secrets

from app.application.ports import TokenGeneratorPort

TOKEN_BYTES = 24  # 192비트(요구는 128비트 이상). 인코딩 길이 32자로 DB 열(64자) 안에 들어감


class SecureTokenGenerator(TokenGeneratorPort):
    """TokenGeneratorPort 구현. secrets 모듈의 URL 안전 토큰을 씀."""

    def new_invite_token(self) -> str:
        """무작위 192비트 URL 안전 토큰을 반환함."""
        return secrets.token_urlsafe(TOKEN_BYTES)
