"""PostgreSQL 기반 사진 메타 저장소 어댑터. ORM 없이 명시적 SQL을 씀(ADR-019)."""
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any

from psycopg import Connection, sql

from app.application.ports import PhotoRepositoryPort
from app.domain.photo import Photo, PhotoPurpose

_COLUMNS = ("photo_key, storage_path, owner_member_id, purpose, width, height, byte_size, uploaded_at, "
            "funding_id, linked_at")


class PostgresPhotoRepository(PhotoRepositoryPort):
    """PhotoRepositoryPort를 share.photo 테이블로 구현함.

    lock_active_batch의 행 잠금은 호출한 연결의 트랜잭션이 끝날 때까지 유지되므로 주기 작업은 UnitOfWork 안에서 호출함.
    """

    def __init__(self, connection_provider: Callable[[], AbstractContextManager[Connection]], schema: str):
        self.connection_provider, self.schema = connection_provider, schema

    def _query(self, template: str) -> sql.Composed:
        """{schema} 자리에 스키마 식별자를 끼운 SQL을 만듦."""
        return sql.SQL(template).format(schema=sql.Identifier(self.schema))

    def add(self, photo: Photo) -> None:
        """사진 메타 1건을 추가함."""
        placeholders = ", ".join(["%s"] * 10)
        query = self._query(f"INSERT INTO {{schema}}.photo ({_COLUMNS}) VALUES ({placeholders})")
        with self.connection_provider() as connection:
            connection.execute(query, (photo.photo_key, photo.storage_path, photo.owner_member_id,
                                       photo.purpose.value, photo.width, photo.height, photo.byte_size,
                                       photo.uploaded_at, photo.funding_id, photo.linked_at))

    def find_by_key(self, photo_key: str) -> Photo | None:
        """사진 키로 1건을 읽음."""
        query = self._query(f"SELECT {_COLUMNS} FROM {{schema}}.photo WHERE photo_key = %s")
        with self.connection_provider() as connection:
            row = connection.execute(query, (photo_key,)).fetchone()
        return self._to_photo(row) if row else None

    def link_to_funding(self, photo_key: str, funding_id: str, linked_at: datetime) -> None:
        """사진을 펀딩에 연결함."""
        query = self._query("UPDATE {schema}.photo SET funding_id = %s, linked_at = %s WHERE photo_key = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (funding_id, linked_at, photo_key))

    def unlink(self, photo_key: str) -> None:
        """사진의 펀딩 연결을 풂."""
        query = self._query("UPDATE {schema}.photo SET funding_id = NULL, linked_at = NULL WHERE photo_key = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (photo_key,))

    def lock_active_batch(self, after_key: str | None, limit: int) -> list[Photo]:
        """after_key 이후 사진을 키 순서로 최대 limit건 읽고 잠금(잠긴 행은 건너뜀)."""
        query = self._query(
            f"SELECT {_COLUMNS} FROM {{schema}}.photo WHERE (%s::text IS NULL OR photo_key > %s) "
            "ORDER BY photo_key LIMIT %s FOR UPDATE SKIP LOCKED"
        )
        with self.connection_provider() as connection:
            rows = connection.execute(query, (after_key, after_key, limit)).fetchall()
        return [self._to_photo(row) for row in rows]

    def delete(self, photo_key: str) -> None:
        """사진 메타 1건을 지움."""
        query = self._query("DELETE FROM {schema}.photo WHERE photo_key = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (photo_key,))

    @staticmethod
    def _to_photo(row: tuple[Any, ...]) -> Photo:
        """조회 행을 도메인 엔티티로 바꿈. UUID 컬럼은 문자열로 변환함."""
        return Photo(photo_key=row[0], storage_path=row[1], owner_member_id=str(row[2]),
                     purpose=PhotoPurpose(row[3]), width=row[4], height=row[5], byte_size=row[6],
                     uploaded_at=row[7], funding_id=str(row[8]) if row[8] is not None else None, linked_at=row[9])
