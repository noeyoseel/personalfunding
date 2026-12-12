"""실제 소켓으로 프록시와 가짜 서비스를 띄워 끝에서 끝까지 확인함(루프백만 사용)."""
import http.client
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from local_gateway.gateway import Gateway
from local_gateway.server import LISTEN_BACKLOG, GatewayServer, http_upstream, make_handler
from tests.conftest import MEMBER_ID, make_settings, make_token


class EchoService(BaseHTTPRequestHandler):
    """받은 요청의 경로 · X-Member-Id · 본문을 JSON으로 돌려줌."""

    def _echo(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        payload = json.dumps({"path": self.path, "member": self.headers.get("X-Member-Id"),
                              "body": body.decode("utf-8")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = _echo

    def log_message(self, *args):
        return


def serve(handler) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def running(keys):
    service = serve(EchoService)
    base = f"http://127.0.0.1:{service.server_address[1]}"
    settings = make_settings(keys[1], upstreams={"member": base, "funding": base, "share": base}, max_body_bytes=1_000_000)
    proxy = serve(make_handler(Gateway(settings, http_upstream(2.0))))
    yield proxy.server_address[1], keys
    proxy.shutdown()
    service.shutdown()


def call(port: int, method: str, path: str, headers: dict | None = None, body: bytes | None = None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    connection.request(method, path, body=body, headers=headers or {})
    reply = connection.getresponse()
    return reply.status, json.loads(reply.read() or b"{}")


def test_end_to_end_jwt_to_service(running):
    port, keys = running
    headers = {"Authorization": f"Bearer {make_token(keys[0])}", "X-Member-Id": "forged", "Content-Type": "application/json"}
    status, body = call(port, "POST", "/api/v1/fundings?x=1", headers, b'{"k":"v"}')
    assert status == 200 and body == {"path": "/api/v1/fundings?x=1", "member": MEMBER_ID, "body": '{"k":"v"}'}


def test_end_to_end_rejects_without_jwt(running):
    port, _ = running
    status, body = call(port, "GET", "/api/v1/fundings/abc", {"X-Member-Id": MEMBER_ID})
    assert status == 401 and body["code"] == "UNAUTHORIZED"


def closed_port() -> int:
    """지금 아무도 듣지 않는 포트 번호(잠깐 열었다가 닫아서 얻음)."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_end_to_end_unreachable_service_is_502(keys):
    dead = f"http://127.0.0.1:{closed_port()}"
    settings = make_settings(keys[1], upstreams={"member": dead, "funding": dead, "share": dead})
    proxy = serve(make_handler(Gateway(settings, http_upstream(8.0))))  # 윈도우는 연결 거절 확인에 2초쯤 걸림
    try:
        status, body = call(proxy.server_address[1], "GET", "/api/v1/invitations/t")
        assert status == 502 and body["code"] == "BAD_GATEWAY"
    finally:
        proxy.shutdown()


def test_server_listen_backlog_is_wide():
    server = GatewayServer(("127.0.0.1", 0), make_handler(None))
    try:
        assert server.request_queue_size == LISTEN_BACKLOG >= 128
        assert server.daemon_threads is True
    finally:
        server.server_close()


def test_burst_of_connections_is_never_refused(keys):
    """동시에 40개를 보내도 연결 거부 없이 모두 응답을 받음."""
    service = serve(EchoService)
    base = f"http://127.0.0.1:{service.server_address[1]}"
    settings = make_settings(keys[1], upstreams={"member": base, "funding": base, "share": base})
    proxy = GatewayServer(("127.0.0.1", 0), make_handler(Gateway(settings, http_upstream(5.0))))
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    headers = {"Authorization": f"Bearer {make_token(keys[0])}"}
    results: list[int] = []
    errors: list[Exception] = []
    barrier = threading.Barrier(40)

    def worker():
        try:
            barrier.wait()
            results.append(call(proxy.server_address[1], "GET", "/api/v1/fundings/x", headers)[0])
        except OSError as error:
            errors.append(error)

    threads = [threading.Thread(target=worker) for _ in range(40)]
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert errors == [] and results == [200] * 40
    finally:
        proxy.shutdown()
        proxy.server_close()
        service.shutdown()
