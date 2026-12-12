"""수정 토큰 어댑터: 신고 ID에 대한 HMAC-SHA256 서명을 토큰으로 씀. 서버에 저장하지 않음."""

import base64
import hashlib
import hmac

from app.application.ports import EditTokenPort


class HmacEditTokenSigner(EditTokenPort):
    """EditTokenPort 구현. 비밀값(EDIT_TOKEN_SECRET)으로 신고 ID를 서명함."""

    def __init__(self, secret: bytes):
        self._secret = secret

    def sign(self, report_id: str) -> str:
        """신고 ID의 서명을 URL 안전 문자열로 반환함. 같은 ID는 항상 같은 값."""
        digest = hmac.new(self._secret, report_id.lower().encode("utf-8"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    def verify(self, report_id: str, token: str) -> bool:
        """토큰이 신고 ID의 서명과 같은지 상수 시간 비교로 확인함."""
        return hmac.compare_digest(self.sign(report_id), token)
