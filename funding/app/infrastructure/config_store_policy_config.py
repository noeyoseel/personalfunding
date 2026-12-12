"""운영 설정값 어댑터(EXT-06): SSM Parameter Store에서 정책값 14개를 읽고 일정 시간 캐시함.

값이 없는 키는 대체값(PolicyDefaultSettings)을 씀. 읽기에 실패하면 마지막 캐시를 쓰고, 캐시도 없으면 StorageError임.
"""

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.application.ports import PolicyConfigPort, StorageError
from app.domain.model import PolicyLimits
from app.infrastructure.settings import PolicyDefaultSettings

logger = logging.getLogger(__name__)


class ConfigStorePolicyConfig(PolicyConfigPort):
    """PolicyConfigPort 구현. 시계는 단조 증가 시간을 돌려주는 함수를 주입받음(시험에서 고정 가능)."""

    def __init__(
        self,
        ssm_client: Any,
        path_prefix: str,
        cache_seconds: int,
        defaults: PolicyDefaultSettings,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self._ssm = ssm_client
        self._prefix = path_prefix.rstrip("/")  # LocalStack · AWS 모두 끝 "/" 없는 경로를 기대함
        self._ttl = cache_seconds
        self._defaults = defaults
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._cached: PolicyLimits | None = None
        self._loaded_at = 0.0

    def get_limits(self) -> PolicyLimits:
        """캐시가 신선하면 캐시를, 아니면 설정 저장소에서 새로 읽어 반환함. 실패 시 마지막 캐시, 없으면 StorageError."""
        with self._lock:
            now = self._monotonic()
            if self._cached is not None and now - self._loaded_at < self._ttl:
                return self._cached
            try:
                self._cached = self._build(self._read_all())
                self._loaded_at = now
            except (BotoCoreError, ClientError, KeyError, ValueError) as error:
                if self._cached is None:
                    raise StorageError("정책 설정을 읽을 수 없음") from error
                logger.warning("정책 설정 읽기 실패, 마지막 캐시 사용: %s", type(error).__name__)
                self._loaded_at = now  # 실패가 계속될 때 요청마다 재시도하지 않도록 다음 만료까지 미룸
            return self._cached

    def _read_all(self) -> dict[str, str]:
        """경로 아래의 모든 매개변수를 이름(마지막 구간) → 값으로 읽음."""
        values: dict[str, str] = {}
        paginator = self._ssm.get_paginator("get_parameters_by_path")
        for page in paginator.paginate(Path=self._prefix, Recursive=True):
            for parameter in page["Parameters"]:
                values[parameter["Name"].rsplit("/", 1)[-1]] = parameter["Value"]
        return values

    def _build(self, values: dict[str, str]) -> PolicyLimits:
        """읽은 값으로 정책 14개를 만듦. 필수 6개가 없으면 KeyError, 선택 8개가 없으면 대체값을 씀."""
        d = self._defaults

        def optional(name: str, default: int) -> int:
            """값이 없으면 대체값, 있으면 정수로 읽음."""
            return int(values[name]) if name in values else default

        return PolicyLimits(
            target_min_amount=int(values["target_min_amount"]),
            target_max_amount=int(values["target_max_amount"]),
            amount_check_daily_limit=int(values["amount_check_daily_limit"]),
            confirm_floor_amount=int(values["confirm_floor_amount"]),
            report_edit_limit=int(values["report_edit_limit"]),
            job_batch_size=int(values["job_batch_size"]),
            active_funding_limit=optional("active_funding_limit", d.active_funding_limit),
            birthday_interval_days=optional("birthday_interval_days", d.birthday_interval_days),
            birthday_max_days=optional("birthday_max_days", d.birthday_max_days),
            participant_limit=optional("participant_limit", d.participant_limit),
            correction_days=optional("correction_days", d.correction_days),
            receiver_delete_days=optional("receiver_delete_days", d.receiver_delete_days),
            report_retention_days=optional("report_retention_days", d.report_retention_days),
            draft_retention_days=optional("draft_retention_days", d.draft_retention_days),
        )
