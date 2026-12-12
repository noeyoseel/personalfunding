"""카카오 로그인(EXT-01) 어댑터: 인가 코드 교환, 사용자 정보 조회, 앱 연결 끊기."""
import logging
from collections.abc import Callable
from typing import Any

import httpx

from app.application.models import MemberError
from app.application.ports import KakaoAuthPort
from app.domain.member import KakaoUserProfile

logger = logging.getLogger(__name__)


class KakaoOAuthGateway(KakaoAuthPort):
    """KakaoAuthPort를 카카오 REST API로 구현함.

    시간 제한은 공유 httpx 클라이언트 호출마다 지정하고, 시간 초과·연결 실패·5xx는 retry_count번 다시 시도함.
    카카오 토큰은 이 호출 안에서만 쓰고 저장하지 않으며, 인가 코드·토큰·키 값은 로그에 남기지 않음.
    """

    def __init__(self, rest_api_key: str, client_secret: str, admin_key: str, auth_base_url: str,
                 api_base_url: str, timeout_seconds: float, retry_count: int,
                 client_factory: Callable[[], httpx.Client]):
        self.rest_api_key, self.client_secret, self.admin_key = rest_api_key, client_secret, admin_key
        self.auth_base_url, self.api_base_url = auth_base_url.rstrip("/"), api_base_url.rstrip("/")
        self.timeout_seconds, self.retry_count, self.client_factory = timeout_seconds, retry_count, client_factory

    def fetch_user_profile(self, auth_code: str, redirect_uri: str) -> KakaoUserProfile:
        """인가 코드를 카카오 토큰으로 바꾸고 사용자 정보를 읽어 옴."""
        kakao_access_token = self._exchange_token(auth_code, redirect_uri)
        return self._fetch_user(kakao_access_token)

    def unlink(self, kakao_member_no: str) -> bool:
        """어드민 키로 앱 연결을 끊음. 실패는 False로 돌려주고 예외를 내지 않음."""
        try:
            response = self._request_with_retry(
                "POST", f"{self.api_base_url}/v1/user/unlink",
                {"Authorization": f"KakaoAK {self.admin_key}"},
                {"target_id_type": "user_id", "target_id": kakao_member_no},
            )
        except MemberError:
            return False
        return response.status_code == 200

    def _exchange_token(self, auth_code: str, redirect_uri: str) -> str:
        """POST /oauth/token. 카카오 4xx는 인가 코드 무효·만료로 봄."""
        data = {"grant_type": "authorization_code", "client_id": self.rest_api_key, "redirect_uri": redirect_uri,
                "code": auth_code}
        if self.client_secret:
            data["client_secret"] = self.client_secret
        response = self._request_with_retry("POST", f"{self.auth_base_url}/oauth/token", {}, data)
        token = self._json(response).get("access_token")
        if response.status_code != 200 or not isinstance(token, str) or not token:
            raise MemberError("INVALID_AUTH_CODE", "로그인을 다시 시도해 주세요", 400)
        return token

    def _fetch_user(self, kakao_access_token: str) -> KakaoUserProfile:
        """GET /v2/user/me. 회원 번호와 닉네임(카카오 계정 프로필 → 속성 순)을 읽음."""
        response = self._request_with_retry(
            "GET", f"{self.api_base_url}/v2/user/me", {"Authorization": f"Bearer {kakao_access_token}"}, None)
        body = self._json(response)
        user_id = body.get("id")
        if response.status_code != 200 or user_id is None:
            raise MemberError("INVALID_AUTH_CODE", "로그인을 다시 시도해 주세요", 400)
        account = body.get("kakao_account") or {}
        nickname = (account.get("profile") or {}).get("nickname") or (body.get("properties") or {}).get("nickname")
        return KakaoUserProfile(kakao_member_no=str(user_id), nickname=nickname if isinstance(nickname, str) else None)

    def _request_with_retry(self, method: str, url: str, headers: dict[str, str],
                            data: dict[str, str] | None) -> httpx.Response:
        """재시도를 포함해 호출함. 4xx는 바로 돌려주고, 끝내 응답이 없거나 5xx면 KAKAO_UNAVAILABLE임."""
        client = self.client_factory()
        for _ in range(self.retry_count + 1):
            try:
                response = client.request(method, url, headers=headers, data=data, timeout=self.timeout_seconds)
            except httpx.HTTPError as error:
                logger.warning("카카오 호출 실패 %s", type(error).__name__)  # 주소·본문이 섞이지 않게 예외 종류만 남김
                continue
            if response.status_code < 500:
                return response
            logger.warning("카카오 호출 5xx 응답 status=%d", response.status_code)
        raise MemberError("KAKAO_UNAVAILABLE", "잠시 뒤 다시 시도해 주세요", 503)

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        """본문이 JSON 객체면 dict, 아니면 빈 dict."""
        try:
            data = response.json()
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}
