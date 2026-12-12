"""시계 어댑터: 시스템 시각(UTC 시간대 포함)을 돌려줌."""

from datetime import UTC, datetime

from app.application.ports import ClockPort


class SystemClock(ClockPort):
    """ClockPort 구현. 시간대가 붙은 현재 시각을 반환함."""

    def now(self) -> datetime:
        """현재 시각(UTC)을 반환함."""
        return datetime.now(UTC)
