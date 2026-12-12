"""PostgreSQL 연결 풀과 트랜잭션 묶음(UnitOfWork) 어댑터."""
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from psycopg import Connection
from psycopg_pool import ConnectionPool

from app.application.ports import UnitOfWorkPort

from .settings import Settings


def create_connection_pool(settings: Settings) -> ConnectionPool:
    """설정으로 연결 풀을 만들어 엶. 애플리케이션 수명 동안 하나만 씀.

    방법: Pod당 연결 수와 대기 시간은 설정값을 따름. 접속 문자열의 비밀번호는 로그에 남기지 않음.
    """
    return ConnectionPool(
        conninfo=settings.db_dsn.get_secret_value(),
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_pool_timeout_seconds,
        open=True,
    )


class SqlUnitOfWork(UnitOfWorkPort):
    """UnitOfWorkPort를 연결 풀의 연결 1개로 구현함.

    begin 이후 저장소가 `connection()`으로 받는 연결은 모두 같은 트랜잭션에 참여함.
    begin 전에는 호출마다 풀 연결을 빌려 쓰고 블록이 끝나면 확정함.
    요청은 한 스레드에서 끝까지 처리되므로 활성 연결은 스레드별로 보관함.
    """

    def __init__(self, connection_factory: Callable[[], AbstractContextManager[Connection]]):
        self.connection_factory = connection_factory
        self._local = threading.local()

    def begin(self) -> None:
        """풀에서 연결을 빌려 트랜잭션을 시작함. 이미 시작했으면 오류임."""
        if getattr(self._local, "context", None) is not None:
            raise RuntimeError("이미 시작된 트랜잭션이 있음")
        context = self.connection_factory()
        self._local.connection = context.__enter__()
        self._local.context = context

    def commit(self) -> None:
        """트랜잭션을 확정하고 연결을 풀에 돌려줌."""
        connection = self.current_connection()
        try:
            connection.commit()
        finally:
            self._release()

    def rollback(self) -> None:
        """트랜잭션을 되돌리고 연결을 풀에 돌려줌. 시작 전이거나 이미 끝났으면 아무 일도 하지 않음."""
        if getattr(self._local, "context", None) is None:
            return
        try:
            self._local.connection.rollback()
        finally:
            self._release()

    def current_connection(self) -> Connection:
        """진행 중인 트랜잭션의 연결을 반환함. 없으면 오류임."""
        connection = getattr(self._local, "connection", None)
        if connection is None:
            raise RuntimeError("시작된 트랜잭션이 없음")
        return connection  # type: ignore[no-any-return]

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        """저장소가 쓰는 연결. 트랜잭션 안이면 그 연결을 그대로, 아니면 풀 연결을 잠깐 빌려 확정함."""
        if getattr(self._local, "context", None) is not None:
            yield self._local.connection
            return
        with self.connection_factory() as connection:
            yield connection

    def _release(self) -> None:
        """빌린 연결을 풀에 돌려주고 스레드별 상태를 비움."""
        context = self._local.context
        self._local.context = None
        self._local.connection = None
        context.__exit__(None, None, None)
