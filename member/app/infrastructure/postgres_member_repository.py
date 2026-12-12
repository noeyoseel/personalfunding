"""PostgreSQL 기반 회원 저장소 어댑터. ORM 없이 명시적 SQL을 씀(ADR-019)."""
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any

from psycopg import Connection, sql

from app.application.ports import MemberRepositoryPort
from app.domain.member import Member

_COLUMNS = "member_id, kakao_member_no, nickname, joined_at, last_login_at"


class PostgresMemberRepository(MemberRepositoryPort):
    """MemberRepositoryPort를 member.member 테이블로 구현함.

    connection_provider는 호출마다 연결을 돌려주는 컨텍스트 매니저임(트랜잭션 안이면 같은 연결).
    스키마 이름은 식별자로 안전하게 끼워 넣고, 값은 모두 바인드 인자로 전달함.
    """

    def __init__(self, connection_provider: Callable[[], AbstractContextManager[Connection]], schema: str):
        self.connection_provider, self.schema = connection_provider, schema

    def _query(self, template: str) -> sql.Composed:
        """{schema} 자리에 스키마 식별자를 끼운 SQL을 만듦."""
        return sql.SQL(template).format(schema=sql.Identifier(self.schema))

    def find_by_kakao_member_no(self, kakao_member_no: str) -> Member | None:
        """카카오 회원 번호로 회원 1건을 읽음."""
        query = self._query(f"SELECT {_COLUMNS} FROM {{schema}}.member WHERE kakao_member_no = %s")
        with self.connection_provider() as connection:
            row = connection.execute(query, (kakao_member_no,)).fetchone()
        return self._to_member(row) if row else None

    def find_by_id(self, member_id: str) -> Member | None:
        """회원 ID로 회원 1건을 읽음."""
        query = self._query(f"SELECT {_COLUMNS} FROM {{schema}}.member WHERE member_id = %s")
        with self.connection_provider() as connection:
            row = connection.execute(query, (member_id,)).fetchone()
        return self._to_member(row) if row else None

    def add(self, member: Member) -> Member:
        """회원 1건을 추가함. 카카오 회원 번호가 겹치면 0행이 들어가므로 다시 읽어 기존 회원을 돌려줌(멱등)."""
        query = self._query(
            "INSERT INTO {schema}.member (member_id, kakao_member_no, nickname, joined_at, last_login_at) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (kakao_member_no) DO NOTHING"
        )
        with self.connection_provider() as connection:
            cursor = connection.execute(query, (member.member_id, member.kakao_member_no, member.nickname,
                                                member.joined_at, member.last_login_at))
            inserted = cursor.rowcount == 1
        if inserted:
            return member
        existing = self.find_by_kakao_member_no(member.kakao_member_no)
        return existing if existing is not None else member

    def update_login(self, member_id: str, nickname: str, logged_in_at: datetime) -> None:
        """닉네임과 마지막 로그인 시각을 수정함."""
        query = self._query("UPDATE {schema}.member SET nickname = %s, last_login_at = %s WHERE member_id = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (nickname, logged_in_at, member_id))

    def delete(self, member_id: str) -> None:
        """회원 1건을 지움."""
        query = self._query("DELETE FROM {schema}.member WHERE member_id = %s")
        with self.connection_provider() as connection:
            connection.execute(query, (member_id,))

    @staticmethod
    def _to_member(row: tuple[Any, ...]) -> Member:
        """조회 행을 도메인 엔티티로 바꿈. UUID 컬럼은 문자열로 변환함."""
        return Member(member_id=str(row[0]), kakao_member_no=row[1], nickname=row[2],
                      joined_at=row[3], last_login_at=row[4])
