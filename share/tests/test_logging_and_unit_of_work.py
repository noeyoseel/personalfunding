"""로그 마스킹 필터와 SqlUnitOfWork 테스트."""
import logging
from contextlib import contextmanager

import pytest

from app.infrastructure.database import SqlUnitOfWork
from app.infrastructure.logging_setup import PersonalDataMaskingFilter


def record(message, *args):
    return logging.LogRecord("t", logging.INFO, __file__, 1, message, args, None)


@pytest.mark.parametrize("text,secret", [
    ("Authorization: Bearer abc.def-123", "abc.def-123"),
    ("POST invite_token=SECRETINVITE&x=1", "SECRETINVITE"),
    ("GET /api/v1/share/previews/k7Qm2xLp9RtV4bNc8sWe1a HTTP/1.1", "k7Qm2xLp9RtV4bNc8sWe1a"),
    ("jwt eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiJhIn0.c2ln", "eyJhbGciOiJFUzI1NiJ9"),
    ("x-internal-token=SECRETINTERNAL", "SECRETINTERNAL"),
])
def test_masking_hides_secret_values(text, secret):
    item = record(text)
    PersonalDataMaskingFilter().filter(item)
    assert secret not in item.getMessage() and "***" in item.getMessage()


def test_masking_applies_after_arguments_are_formatted_and_keeps_plain_text():
    item = record("token=%s member_id=%s", "x", "m-1")
    item.msg = "access_token=%s member_id=%s"
    item.args = ("SECRETTOKEN", "m-1")
    assert PersonalDataMaskingFilter().filter(item) is True
    assert "SECRETTOKEN" not in item.getMessage() and "member_id=m-1" in item.getMessage()


def test_masking_keeps_uvicorn_access_log_arguments_formattable():
    """uvicorn 접근 로그처럼 인자 5개를 풀어 쓰는 포맷터가 가림 뒤에도 동작함."""
    item = logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
                             ("127.0.0.1:5000", "GET", "/x?access_token=SECRETTOKEN", "1.1", 200), None)
    PersonalDataMaskingFilter().filter(item)
    client, method, path, version, status = item.args
    assert (client, method, version, status) == ("127.0.0.1:5000", "GET", "1.1", 200)
    assert "SECRETTOKEN" not in item.getMessage() and "***" in item.getMessage()


def test_masking_handles_non_string_message_and_mapping_arguments():
    item = logging.LogRecord("t", logging.INFO, __file__, 1, "token %(t)s", ({"t": "Bearer abc.def"},), None)
    PersonalDataMaskingFilter().filter(item)
    assert "abc.def" not in item.getMessage()
    plain = logging.LogRecord("t", logging.INFO, __file__, 1, "%d items", (3,), None)
    PersonalDataMaskingFilter().filter(plain)
    assert plain.getMessage() == "3 items" and plain.args == (3,)


class FakeConnection:
    def __init__(self):
        self.events = []

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")


def make_uow():
    state = {"opened": 0, "closed": 0, "connections": []}

    @contextmanager
    def factory():
        connection = FakeConnection()
        state["opened"] += 1
        state["connections"].append(connection)
        try:
            yield connection
        finally:
            state["closed"] += 1

    return SqlUnitOfWork(factory), state


def test_connections_inside_transaction_are_the_same_and_released_on_commit():
    uow, state = make_uow()
    uow.begin()
    with uow.connection() as first, uow.connection() as second:
        assert first is second
    uow.commit()
    assert state["opened"] == 1 and state["closed"] == 1
    assert state["connections"][0].events == ["commit"]


def test_rollback_releases_connection_and_is_repeatable():
    uow, state = make_uow()
    uow.begin()
    uow.rollback()
    uow.rollback()  # 반복 호출 허용
    assert state["connections"][0].events == ["rollback"] and state["closed"] == 1


def test_outside_transaction_each_call_borrows_its_own_connection():
    uow, state = make_uow()
    with uow.connection():
        pass
    with uow.connection():
        pass
    assert state["opened"] == state["closed"] == 2


def test_begin_twice_or_current_connection_without_begin_is_an_error():
    uow, _ = make_uow()
    with pytest.raises(RuntimeError):
        uow.current_connection()
    uow.begin()
    with pytest.raises(RuntimeError):
        uow.begin()
    uow.rollback()
