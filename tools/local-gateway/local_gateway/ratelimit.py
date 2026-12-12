"""고정 창 요청 횟수 제한(WAF 요청 비율 규칙의 로컬 대응). 서버 메모리만 쓰고 재시작하면 초기화됨."""
import hashlib
import hmac
import os
import threading
import time
from collections.abc import Callable

from .routes import WINDOW_SECONDS, RateRule


class FixedWindowLimiter:
    """규칙 · 대상별로 5분 창 안의 요청 수를 세고 한도를 넘으면 막음.

    대상(접속 IP, 경로의 초대 토큰)은 원문 대신 실행마다 새로 만든 비밀값으로 해시해서 키로 씀(cache-db-design 4.2).
    """

    def __init__(self, clock: Callable[[], float] = time.time, secret: bytes | None = None):
        self._clock = clock
        self._secret = secret or os.urandom(32)
        self._counts: dict[tuple[str, str, int], int] = {}
        self._lock = threading.Lock()

    def allow(self, rule: RateRule, client_ip: str, path: str) -> bool:
        """이번 요청을 세고, 한도 이내면 True. 한도를 넘은 요청은 False(그 요청도 셈에 포함하지 않음)."""
        subject = f"{client_ip}|{path}" if rule.per_path else client_ip
        digest = hmac.new(self._secret, subject.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
        window = int(self._clock() // WINDOW_SECONDS) * WINDOW_SECONDS
        key = (rule.rule_id, digest, window)
        with self._lock:
            self._purge(window)
            used = self._counts.get(key, 0)
            if used >= rule.limit:
                return False
            self._counts[key] = used + 1
            return True

    def retry_after_seconds(self) -> int:
        """현재 창이 끝날 때까지 남은 초(응답 Retry-After 값)."""
        now = self._clock()
        return max(1, int(WINDOW_SECONDS - (now % WINDOW_SECONDS)))

    def _purge(self, current_window: int) -> None:
        """지난 창의 카운터를 지움(락을 잡은 상태에서 호출)."""
        for key in [k for k in self._counts if k[2] < current_window]:
            del self._counts[key]
