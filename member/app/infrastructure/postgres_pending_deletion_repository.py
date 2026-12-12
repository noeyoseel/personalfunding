"""PostgreSQL 기반 탈퇴 삭제 대기 저장소 어댑터."""
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime

from psycopg import Connection, sql

from app.application.ports import PendingDeletionRepositoryPort
from app.domain.member import PendingDeletion


class PostgresPendingDeletionRepository(PendingDeletionRepositoryPort):
    """PendingDeletionRepositoryPort를 member.pending_deletion 테이블로 구현함.

    lock_oldest의 행 잠금은 호출한 연결의 트랜잭션이 끝날 때까지 유지되므로,
    주기 작업은 UnitOfWork 안에서 호출해야 함.
    """

    def __init__(self, connection_provider: Callable[[], AbstractContextManager[Connection]], schema: str):
        self.connection_provider, self.schema = connection_provider, schema

    def _query(self, template: str) -> sql.Composed:
        """{schema} 자리에 스키마 식별자를 끼운 SQL을 만듦."""
        return sql.SQL(template).format(schema=sql.Identifier(self.schema))

    def add(self, member_id: str, requested_at: datetime) -> None:
        """삭제 대기 1건을 추가함(시도 횟수 0). 이미 있으면 무시함."""
        query = self._query(
            "INSERT INTO {schema}.pending_deletion (member_id, requested_at, attempt_count) VALUES (%s, %s, 0) "
            "ON CONFLICT (member_id) DO NOTHING"
        )
        with self.connection_provider() as connection:
            connection.execute(query, (member_id, requested_at))

    def lock_oldest(self, limit: int) -> list[PendingDeletion]:
        """오래된 순으로 최대 limit건을 읽고 잠금. 다른 실행이 잠근 행은 건너뜀."""
        query = self._query(
            "SELECT member_id, requested_at, attempt_count, last_failed_at FROM {schema}.pending_deletion "
            "ORDER BY requested_at, member_id LIMIT %s FOR UPDATE SKIP LOCKED"
        )
        with self.connection_provider() as connection:
            rows = connection.execute(query, (limit,)).fetchall()
        return [PendingDeletion(member_id=str(r[0]), requested_at=r[1], attempt_count=r[2], last_failed_at=r[3])
                for r in rows]

    def remove(self, member_id: str) -> None:
        """삭제 대기 1건을 지움."""
        query = self._query("DELETE FROM {schema}.pending_deletion WHERE member_id = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (member_id,))

    def record_failure(self, member_id: str, failed_at: datetime) -> int:
        """시도 횟수를 1 올리고 마지막 실패 시각을 기록해, 올라간 횟수를 돌려줌. 대상이 없으면 0."""
        query = self._query(
            "UPDATE {schema}.pending_deletion SET attempt_count = attempt_count + 1, last_failed_at = %s "
            "WHERE member_id = %s RETURNING attempt_count"
        )
        with self.connection_provider() as connection:
            row = connection.execute(query, (failed_at, member_id)).fetchone()
        return int(row[0]) if row else 0

    def count(self) -> int:
        """남은 삭제 대기 건수를 셈."""
        query = self._query("SELECT count(*) FROM {schema}.pending_deletion")
        with self.connection_provider() as connection:
            row = connection.execute(query).fetchone()
        return int(row[0]) if row else 0
