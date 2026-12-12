"""CDN 캐시 무효화 어댑터: 운영은 CloudFront(EXT-05), 로컬은 호출 기록만 남기는 대체 구현."""
import logging
import uuid
from collections.abc import Callable
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.application.ports import CdnInvalidationPort

logger = logging.getLogger(__name__)


class CloudFrontInvalidator(CdnInvalidationPort):
    """CdnInvalidationPort를 CloudFront 무효화 요청 1회로 구현함. 실패는 False로 돌려주고 예외를 내지 않음."""

    def __init__(self, distribution_id: str, timeout_seconds: float, retry_count: int,
                 client_factory: Callable[[], Any]):
        self.distribution_id, self.timeout_seconds, self.retry_count = distribution_id, timeout_seconds, retry_count
        self.client_factory = client_factory  # 시간 제한·재시도는 클라이언트 설정이 맡음

    def invalidate(self, storage_paths: list[str]) -> bool:
        """경로 목록을 한 번의 무효화 요청으로 보냄. 접수되면 True."""
        paths = [f"/{path}" for path in storage_paths]
        try:
            batch = {"Paths": {"Quantity": len(paths), "Items": paths}, "CallerReference": str(uuid.uuid4())}
            self.client_factory().create_invalidation(DistributionId=self.distribution_id, InvalidationBatch=batch)
        except (BotoCoreError, ClientError):
            return False
        return True


class RecordingCdnInvalidator(CdnInvalidationPort):
    """로컬 개발용 대체 구현. 실제 CDN이 없으므로 요청한 경로 수만 로그로 남기고 접수로 처리함."""

    def invalidate(self, storage_paths: list[str]) -> bool:
        """무효화 요청을 기록만 함."""
        logger.info("CDN 무효화 요청 기록(로컬 대체) paths=%d", len(storage_paths))
        return True
