"""PostgreSQL 기반 측정 기록 어댑터. 추가 전용이며 개인정보 컬럼이 없음(NFR-21)."""
from collections.abc import Callable
from contextlib import AbstractContextManager

from psycopg import Connection, sql

from app.application.models import ActivityLogEntry
from app.application.ports import ActivityLogPort


class PostgresActivityLogRepository(ActivityLogPort):
    """ActivityLogPort를 share.activity_log 테이블로 구현함."""

    def __init__(self, connection_provider: Callable[[], AbstractContextManager[Connection]], schema: str):
        self.connection_provider, self.schema = connection_provider, schema

    def append(self, entry: ActivityLogEntry) -> None:
        """측정 기록 1건을 추가함."""
        query = sql.SQL(
            "INSERT INTO {schema}.activity_log (event_name, occurred_at, funding_id, step, choice, amount) "
            "VALUES (%s, %s, %s, %s, %s, %s)"
        ).format(schema=sql.Identifier(self.schema))
        with self.connection_provider() as connection:
            connection.execute(query, (entry.event_name, entry.occurred_at, entry.funding_id, entry.step,
                                       entry.choice, entry.amount))
