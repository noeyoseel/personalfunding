"""시스템 시계 어댑터."""
from datetime import UTC, datetime

from app.application.ports import ClockPort


class SystemClock(ClockPort):
    """ClockPort를 시스템 시각(UTC)으로 구현함."""

    def now(self) -> datetime:
        """현재 UTC 시각을 타임존 포함으로 반환함."""
        return datetime.now(UTC)
