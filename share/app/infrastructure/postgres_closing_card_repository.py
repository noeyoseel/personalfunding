"""PostgreSQL 기반 마무리 카드 저장소 어댑터."""
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from psycopg import Connection, sql

from app.application.ports import ClosingCardRepositoryPort
from app.domain.closing_card import ClosingCard

_COLUMNS = "funding_id, owner_member_id, phrase_id, has_extra_line, photo_key, invite_token_hash, saved_at"


class PostgresClosingCardRepository(ClosingCardRepositoryPort):
    """ClosingCardRepositoryPort를 share.closing_card 테이블로 구현함. 펀딩 1개당 카드 1장."""

    def __init__(self, connection_provider: Callable[[], AbstractContextManager[Connection]], schema: str):
        self.connection_provider, self.schema = connection_provider, schema

    def _query(self, template: str) -> sql.Composed:
        """{schema} 자리에 스키마 식별자를 끼운 SQL을 만듦."""
        return sql.SQL(template).format(schema=sql.Identifier(self.schema))

    def upsert(self, card: ClosingCard) -> str | None:
        """카드를 추가하거나 덮어쓰고 이전 카드의 사진 키를 돌려줌.

        방법: 덮어쓰기 전 행을 잠그며 읽어 이전 사진 키를 얻은 뒤 같은 트랜잭션에서 갱신함.
        """
        select_query = self._query("SELECT photo_key FROM {schema}.closing_card WHERE funding_id = %s FOR UPDATE")
        upsert_query = self._query(
            f"INSERT INTO {{schema}}.closing_card ({_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (funding_id) DO UPDATE SET phrase_id = EXCLUDED.phrase_id, "
            "has_extra_line = EXCLUDED.has_extra_line, photo_key = EXCLUDED.photo_key, "
            "invite_token_hash = EXCLUDED.invite_token_hash, saved_at = EXCLUDED.saved_at"
        )
        with self.connection_provider() as connection:
            previous = connection.execute(select_query, (card.funding_id,)).fetchone()
            connection.execute(upsert_query, (card.funding_id, card.owner_member_id, card.phrase_id,
                                              card.has_extra_line, card.photo_key, card.invite_token_hash,
                                              card.saved_at))
        return previous[0] if previous else None

    def find_by_invite_token_hash(self, invite_token_hash: str) -> ClosingCard | None:
        """초대 토큰 해시로 카드 1건을 읽음."""
        query = self._query(f"SELECT {_COLUMNS} FROM {{schema}}.closing_card WHERE invite_token_hash = %s")
        with self.connection_provider() as connection:
            row = connection.execute(query, (invite_token_hash,)).fetchone()
        return self._to_card(row) if row else None

    def list_funding_ids(self, after_id: str | None, limit: int) -> list[str]:
        """after_id 이후 카드의 펀딩 ID를 ID 순서로 최대 limit건 읽음."""
        query = self._query(
            "SELECT funding_id FROM {schema}.closing_card WHERE (%s::uuid IS NULL OR funding_id > %s::uuid) "
            "ORDER BY funding_id LIMIT %s"
        )
        with self.connection_provider() as connection:
            rows = connection.execute(query, (after_id, after_id, limit)).fetchall()
        return [str(row[0]) for row in rows]

    def delete(self, funding_id: str) -> None:
        """카드 1건을 지움."""
        query = self._query("DELETE FROM {schema}.closing_card WHERE funding_id = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (funding_id,))

    @staticmethod
    def _to_card(row: tuple[Any, ...]) -> ClosingCard:
        """조회 행을 도메인 엔티티로 바꿈. UUID 컬럼은 문자열로 변환함."""
        return ClosingCard(funding_id=str(row[0]), owner_member_id=str(row[1]), phrase_id=row[2],
                           has_extra_line=row[3], photo_key=row[4], invite_token_hash=row[5], saved_at=row[6])
