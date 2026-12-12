"""트랜잭션 어댑터: psycopg 연결 풀 위에서 요청별 트랜잭션을 열고, 저장소들이 같은 연결을 쓰게 함."""

import functools
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, ParamSpec, TypeVar, cast

import psycopg
from psycopg import errors as pg_errors
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

from app.application.ports import RepositoryConflict, StorageError, UnitOfWorkPort

P = ParamSpec("P")
R = TypeVar("R")

DictConnection = psycopg.Connection[dict[str, Any]]  # 행을 이름으로 읽는 연결
_SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")  # search_path에 넣는 스키마 이름은 식별자 형식만 허용함
_current: ContextVar[DictConnection | None] = ContextVar("funding_current_connection", default=None)


def current_connection() -> DictConnection:
    """현재 트랜잭션의 연결을 반환함. 트랜잭션 밖에서 부르면 프로그램 오류이므로 StorageError를 올림."""
    connection = _current.get()
    if connection is None:
        raise StorageError("트랜잭션 밖에서 저장소를 사용함")
    return connection


def translate_db_errors(func: Callable[P, R]) -> Callable[P, R]:
    """psycopg 오류를 포트 오류(유일 제약 → RepositoryConflict, 그 밖 → StorageError)로 바꾸는 데코레이터."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return func(*args, **kwargs)
        except pg_errors.UniqueViolation as error:
            raise RepositoryConflict(error.diag.constraint_name or "unique violation") from error
        except (psycopg.Error, PoolTimeout) as error:
            raise StorageError(type(error).__name__) from error

    return wrapper


def create_pool(dsn: str, schema: str, min_size: int, max_size: int, timeout_seconds: float) -> ConnectionPool:
    """연결 풀을 만들고 백그라운드로 엶. DB가 아직 안 떠 있어도 앱은 기동하고 첫 요청에서 503이 됨.

    스키마 이름이 식별자 형식이 아니면 ValueError를 올림.
    """
    if not _SCHEMA_NAME.match(schema):
        raise ValueError("DB_SCHEMA 형식이 올바르지 않음")
    pool = ConnectionPool(
        dsn,
        min_size=min_size,
        max_size=max_size,
        timeout=timeout_seconds,
        kwargs={"row_factory": dict_row, "options": f"-c search_path={schema}"},
        open=False,
    )
    pool.open(wait=False)
    return pool


class SqlUnitOfWork(UnitOfWorkPort):
    """UnitOfWorkPort 구현. 블록 단위로 연결 1개를 빌려 커밋 · 롤백함."""

    def __init__(self, pool: ConnectionPool):
        self._pool = pool

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """트랜잭션을 시작함. 정상 종료 시 커밋, 예외 시 롤백하고 연결을 풀에 돌려줌."""
        if _current.get() is not None:
            raise StorageError("트랜잭션을 중첩할 수 없음")
        try:
            with self._pool.connection() as connection:
                token = _current.set(cast(DictConnection, connection))
                try:
                    yield
                finally:
                    _current.reset(token)
        except pg_errors.UniqueViolation as error:
            raise RepositoryConflict(error.diag.constraint_name or "unique violation") from error
        except (psycopg.Error, PoolTimeout) as error:
            raise StorageError(type(error).__name__) from error
