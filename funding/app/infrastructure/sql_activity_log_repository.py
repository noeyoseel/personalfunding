"""측정 기록 저장소 어댑터: 추가 전용. 개인정보 없는 값만 받음(NFR-21)."""

from datetime import datetime

from app.application.models import ActivityLogEntry
from app.application.ports import ActivityLogPort
from app.infrastructure.sql_unit_of_work import current_connection, translate_db_errors


class SqlActivityLogRepository(ActivityLogPort):
    """ActivityLogPort 구현."""

    @translate_db_errors
    def record(self, entry: ActivityLogEntry) -> None:
        """기록 한 줄을 추가함."""
        current_connection().execute(
            "INSERT INTO activity_log (event_name, occurred_at, funding_id, step, choice, amount) "
            "VALUES (%s, %s, %s::uuid, %s, %s, %s)",
            (entry.event_name, entry.occurred_at, entry.funding_id, entry.step, entry.choice, entry.amount),
        )

    @translate_db_errors
    def count_since(self, event_name: str, funding_id: str, since: datetime) -> int:
        """펀딩별 이벤트 횟수를 셈."""
        row = (
            current_connection()
            .execute(
                "SELECT count(*) AS n FROM activity_log WHERE funding_id = %s::uuid AND event_name = %s "
                "AND occurred_at >= %s",
                (funding_id, event_name, since),
            )
            .fetchone()
        )
        assert row is not None
        return int(row["n"])
