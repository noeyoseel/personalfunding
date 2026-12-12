"""모든 응답에 Cache-Control: no-store를 붙이는 미들웨어."""
from collections.abc import Awaitable, Callable

from fastapi import Request, Response


async def add_no_store_header(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """응답이 중간에 저장되지 않도록 no-store 헤더를 붙임(토큰·회원 정보 보호)."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response
