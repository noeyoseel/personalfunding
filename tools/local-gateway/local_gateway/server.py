"""표준 라이브러리 HTTP 서버로 Gateway를 노출하고, 서비스 호출은 http.client로 보냄."""
import http.client
import logging
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .gateway import Gateway, GatewayRequest, GatewayResponse, UpstreamCall, UpstreamError
from .routes import mask_path
from .settings import GatewaySettings, SettingsError

logger = logging.getLogger("local_gateway")
BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
LISTEN_BACKLOG = 128  # 동시에 몰리는 접속이 대기줄(기본 5)에서 거부되지 않게 함


class GatewayServer(ThreadingHTTPServer):
    """접속 대기줄을 넓힌 스레드 HTTP 서버. 요청마다 스레드를 만들며 종료 때 기다리지 않음."""

    request_queue_size = LISTEN_BACKLOG
    daemon_threads = True


def http_upstream(timeout_seconds: float):
    """서비스를 실제 HTTP로 호출하는 함수를 만듦(응답은 전부 읽어 돌려줌)."""

    def call(request: UpstreamCall) -> GatewayResponse:
        target = urlsplit(request.base_url)
        connection = http.client.HTTPConnection(target.hostname, target.port, timeout=timeout_seconds)
        try:
            connection.request(request.method, request.path_and_query, body=request.body or None, headers=request.headers)
            reply = connection.getresponse()
            return GatewayResponse(reply.status, list(reply.getheaders()), reply.read())
        except TimeoutError as error:
            raise UpstreamError(timeout=True) from error
        except (OSError, http.client.HTTPException) as error:
            raise UpstreamError(timeout=isinstance(error, socket.timeout)) from error
        finally:
            connection.close()

    return call


def make_handler(gateway: Gateway):
    """Gateway를 부르는 요청 처리기 클래스를 만듦."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self) -> None:
            parts = urlsplit(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length and self.command in BODY_METHODS else b""
            request = GatewayRequest(self.command, parts.path, parts.query, dict(self.headers.items()), body,
                                     self.client_address[0])
            response = gateway.handle(request)
            self.send_response(response.status)
            for name, value in response.headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(response.body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response.body)
            logger.info("%s %s -> %d", self.command, mask_path(parts.path), response.status)  # 쿼리 · 토큰은 남기지 않음

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_HEAD = _serve

        def log_message(self, format: str, *args) -> None:  # noqa: A002 - 기본 접근 로그(토큰 포함 가능) 끔
            return

    return Handler


def main() -> None:
    """환경변수 설정으로 프록시를 띄움."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = GatewaySettings.from_env()
    except SettingsError as error:
        sys.exit(f"설정 오류: {error}")
    gateway = Gateway(settings, http_upstream(settings.upstream_timeout_seconds))
    server = GatewayServer((settings.host, settings.port), make_handler(gateway))
    logger.info("local-gateway 시작 %s:%d -> %s", settings.host, settings.port, ", ".join(sorted(settings.upstreams)))
    server.serve_forever()
