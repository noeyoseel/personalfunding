"""서비스 간 내부 호출용 HTTP 클라이언트. 내부 호출 토큰 첨부, 시간 제한, 재시도를 맡음."""
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InternalResponse:
    """내부 호출 응답. 본문이 JSON이 아니면 body는 None임."""

    status_code: int
    body: dict[str, Any] | None


class InternalCallError(Exception):
    """재시도 뒤에도 응답을 받지 못함(시간 초과·연결 실패)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class InternalHttpClient:
    """X-Internal-Token을 붙여 내부 API를 호출함.

    시간 제한은 httpx 클라이언트에 설정돼 있고, 시간 초과·연결 실패·5xx는 retry_count번까지 다시 시도함.
    4xx는 다시 시도해도 같으므로 바로 돌려줌. 요청 본문·쿼리는 로그에 남기지 않음.
    """

    def __init__(self, base_url: str, internal_token: str, timeout_seconds: float, retry_count: int,
                 client_factory: Callable[[], httpx.Client]):
        self.base_url, self.internal_token = base_url.rstrip("/"), internal_token
        self.timeout_seconds, self.retry_count = timeout_seconds, retry_count
        self.client_factory = client_factory  # 공유 httpx 클라이언트를 돌려줌(닫지 않음)

    def get_json(self, path: str, params: dict[str, str] | None = None) -> InternalResponse:
        """GET 호출. 예외: 응답이 없으면 InternalCallError."""
        return self._send("GET", path, params, None)

    def post_json(self, path: str, body: dict[str, Any]) -> InternalResponse:
        """POST 호출(JSON 본문). 예외: 응답이 없으면 InternalCallError."""
        return self._send("POST", path, None, body)

    def _send(self, method: str, path: str, params: dict[str, str] | None,
              body: dict[str, Any] | None) -> InternalResponse:
        """재시도 포함 전송. 5xx가 계속되면 마지막 5xx 응답을, 응답이 없으면 InternalCallError를 냄."""
        client = self.client_factory()
        last_error = "알 수 없는 오류"
        last_response: InternalResponse | None = None
        for _ in range(self.retry_count + 1):
            try:
                response = client.request(
                    method, f"{self.base_url}{path}", params=params, json=body,
                    headers={"X-Internal-Token": self.internal_token}, timeout=self.timeout_seconds,
                )
            except httpx.HTTPError as error:
                last_error, last_response = type(error).__name__, None  # 주소·본문이 섞일 수 있어 예외 종류만 남김
                continue
            if self._is_retryable(response.status_code):
                last_response = InternalResponse(response.status_code, self._json_or_none(response))
                continue
            return InternalResponse(response.status_code, self._json_or_none(response))
        if last_response is not None:
            return last_response
        raise InternalCallError(last_error)

    @staticmethod
    def _is_retryable(status_code: int | None) -> bool:
        """재시도 대상인지 판단함. 5xx만 해당함(응답 없음은 호출부에서 처리)."""
        return status_code is not None and status_code >= 500

    @staticmethod
    def _json_or_none(response: httpx.Response) -> dict[str, Any] | None:
        """본문이 JSON 객체면 dict, 아니면 None."""
        try:
            data = response.json()
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
