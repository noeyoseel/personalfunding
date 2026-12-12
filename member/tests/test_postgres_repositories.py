"""PostgreSQL 어댑터 통합 테스트. 로컬 DB(DB_DSN · DB_SCHEMA 환경변수)가 있을 때만 실행하며 각 테스트는 롤백함."""
import os
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from app.domain.member import Member
from app.infrastructure.postgres_member_repository import PostgresMemberRepository
from app.infrastructure.postgres_pending_deletion_repository import PostgresPendingDeletionRepository

DSN, SCHEMA = os.environ.get("DB_DSN"), os.environ.get("DB_SCHEMA")
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

pytestmark = pytest.mark.skipif(not (DSN and SCHEMA), reason="DB_DSN · DB_SCHEMA 환경변수가 없어 건너뜀")


@pytest.fixture
def connection():
    """테스트마다 하나의 연결을 쓰고 끝나면 롤백해 데이터를 남기지 않음."""
    try:
        conn = psycopg.connect(DSN)
    except psycopg.OperationalError:
        pytest.skip("로컬 DB에 연결할 수 없어 건너뜀")
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def provider(connection):
    @contextmanager
    def same_connection():
        yield connection

    return same_connection


def new_member(number: str) -> Member:
    return Member(str(uuid.uuid4()), number, "민지", NOW, NOW)


def test_member_add_find_update_delete_roundtrip(provider):
    repo, number = PostgresMemberRepository(provider, SCHEMA), f"it-{uuid.uuid4().hex[:12]}"
    member = new_member(number)
    assert repo.add(member) == member
    assert repo.find_by_id(member.member_id) == member
    assert repo.find_by_kakao_member_no(number) == member
    later = NOW + timedelta(hours=1)
    repo.update_login(member.member_id, "새이름", later)
    updated = repo.find_by_id(member.member_id)
    assert (updated.nickname, updated.last_login_at) == ("새이름", later)
    repo.delete(member.member_id)
    assert repo.find_by_id(member.member_id) is None
    repo.delete(member.member_id)  # 없어도 오류 없음


def test_member_add_with_same_kakao_number_returns_existing_member(provider):
    """동시 첫 로그인 중복: 두 번째 add는 기존 회원을 돌려줌(멱등)."""
    repo, number = PostgresMemberRepository(provider, SCHEMA), f"it-{uuid.uuid4().hex[:12]}"
    first, second = new_member(number), new_member(number)
    repo.add(first)
    assert repo.add(second).member_id == first.member_id


def test_pending_deletion_lifecycle(provider):
    repo = PostgresPendingDeletionRepository(provider, SCHEMA)
    ids = [str(uuid.uuid4()) for _ in range(3)]
    base = NOW + timedelta(days=3650)  # 기존 데이터보다 항상 뒤라서 아래 순서 확인이 안정적임
    for index, member_id in enumerate(reversed(ids)):
        repo.add(member_id, base + timedelta(minutes=index))
    repo.add(ids[0], base)  # 중복 추가는 무시
    before = repo.count()
    locked = [p for p in repo.lock_oldest(1000) if p.member_id in ids]
    assert [p.member_id for p in locked] == list(reversed(ids))
    assert all(p.attempt_count == 0 and p.last_failed_at is None for p in locked)
    assert repo.record_failure(ids[0], NOW) == 1
    assert repo.record_failure(ids[0], NOW) == 2
    assert repo.record_failure(str(uuid.uuid4()), NOW) == 0  # 대상 없음
    repo.remove(ids[0])
    assert repo.count() == before - 1


def test_lock_oldest_skips_rows_locked_by_another_transaction(provider, connection):
    """다른 트랜잭션이 잠근 행은 건너뜀(겹친 주기 중복 처리 방지)."""
    repo = PostgresPendingDeletionRepository(provider, SCHEMA)
    member_id = str(uuid.uuid4())
    repo.add(member_id, NOW + timedelta(days=3650))
    connection.commit()  # 다른 연결에서 보이도록 확정함. 끝나면 직접 지움
    try:
        assert member_id in [p.member_id for p in repo.lock_oldest(1000)]  # 이 연결이 행을 잠금
        with psycopg.connect(DSN) as other:
            other_repo = PostgresPendingDeletionRepository(_provider_of(other), SCHEMA)
            assert member_id not in [p.member_id for p in other_repo.lock_oldest(1000)]
    finally:
        connection.rollback()
        repo.remove(member_id)
        connection.commit()


def _provider_of(conn):
    @contextmanager
    def same():
        yield conn

    return same
