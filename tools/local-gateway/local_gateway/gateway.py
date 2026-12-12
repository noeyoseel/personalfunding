"""프록시 핵심 처리: 경로 분배 → JWT 검증 → X-Member-Id 덮어쓰기 → 횟수 제한 → 서비스 호출.

HTTP 서버와 분리해 두어 네트워크 없이 시험함. 서비스 호출은 upstream 함수로 주입받음.
"""
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from . import authorizer
from .authorizer import Unauthorized
from .ratelimit import FixedWindowLimiter
from .routes import resolve
from .settings import GatewaySettings

MEMBER_ID_HEADER = "X-Member-Id"
# 바깥에서 들어온 값은 항상 버림: 서비스가 신뢰하는 헤더는 이 프록시만 채울 수 있어야 함(HighLevel 11.2.1)
STRIPPED_REQUEST_HEADERS = frozenset(
    {"x-member-id", "x-internal-token", "x-operator-id", "authorization", "host", "connection", "keep-alive",
     "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "content-length", "x-forwarded-for",
     "x-forwarded-proto", "x-forwarded-host"}
)
STRIPPED_RESPONSE_HEADERS = frozenset(
    {"connection", "keep-alive", "transfer-encoding", "upgrade", "content-length", "server", "date"}
)
CORS_ALLOW_METHODS = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
CORS_DEFAULT_ALLOW_HEADERS = "Authorization,Content-Type,X-Edit-Token"
JSON_CONTENT_TYPE = "application/json"


@dataclass(frozen=True)
class GatewayRequest:
    """프록시가 받은 요청."""

    method: str
    path: str
    query: str
    headers: Mapping[str, str]
    body: bytes
    client_ip: str


@dataclass
class GatewayResponse:
    """프록시가 돌려줄 응답."""

    status: int
    headers: list[tuple[str, str]] = field(default_factory=list)
    body: bytes = b""


@dataclass(frozen=True)
class UpstreamCall:
    """서비스로 보낼 요청."""

    base_url: str
    method: str
    path_and_query: str
    headers: dict[str, str]
    body: bytes


class UpstreamError(Exception):
    """서비스에 닿지 못함. timeout이면 504, 아니면 502로 답함."""

    def __init__(self, timeout: bool):
        super().__init__("upstream timeout" if timeout else "upstream unreachable")
        self.timeout = timeout


Upstream = Callable[[UpstreamCall], GatewayResponse]


def error_response(status: int, code: str, message: str, extra: list[tuple[str, str]] | None = None) -> GatewayResponse:
    """명세의 공통 오류 응답 형식({code, message})으로 답함."""
    body = json.dumps({"code": code, "message": message}, ensure_ascii=False).encode("utf-8")
    return GatewayResponse(status, [("Content-Type", JSON_CONTENT_TYPE)] + (extra or []), body)


class Gateway:
    """로컬 API 진입점."""

    def __init__(self, settings: GatewaySettings, upstream: Upstream, limiter: FixedWindowLimiter | None = None):
        self.settings, self.upstream = settings, upstream
        self.limiter = limiter or FixedWindowLimiter()

    def handle(self, request: GatewayRequest) -> GatewayResponse:
        """요청 하나를 처리하고 CORS 헤더까지 붙여 응답을 만듦."""
        origin = _header(request.headers, "origin")
        if request.method == "OPTIONS":
            response = self._preflight(request, origin)
        else:
            response = self._route(request)
        return self._with_cors(response, origin)

    def _route(self, request: GatewayRequest) -> GatewayResponse:
        if request.path == "/health" and request.method == "GET":
            return GatewayResponse(200, [("Content-Type", JSON_CONTENT_TYPE)], b'{"status":"UP"}')
        route = resolve(request.method, request.path)
        if route is None:
            return error_response(404, "NOT_FOUND", "찾을 수 없어요")
        if len(request.body) > self.settings.max_body_bytes:
            return error_response(413, "PAYLOAD_TOO_LARGE", "파일이 너무 커요")
        member_id = None
        if route.requires_auth:
            try:
                member_id = authorizer.authorize(_header(request.headers, "authorization"), self.settings.public_key_pem)
            except Unauthorized:
                return error_response(401, "UNAUTHORIZED", "다시 로그인해 주세요")
        if route.rate_rule and self.settings.rate_limit_enabled:
            if not self.limiter.allow(route.rate_rule, request.client_ip, request.path):
                return error_response(429, "TOO_MANY_REQUESTS", "잠시 뒤 다시 시도해 주세요",
                                      [("Retry-After", str(self.limiter.retry_after_seconds()))])
        call = self._build_call(request, route.service, member_id)
        try:
            upstream_response = self.upstream(call)
        except UpstreamError as error:
            if error.timeout:
                return error_response(504, "GATEWAY_TIMEOUT", "응답이 늦어지고 있어요")
            return error_response(502, "BAD_GATEWAY", "서버에 연결하지 못했어요")
        upstream_response.headers = [(k, v) for k, v in upstream_response.headers
                                    if k.lower() not in STRIPPED_RESPONSE_HEADERS and not k.lower().startswith("access-control-")]
        return upstream_response

    def _build_call(self, request: GatewayRequest, service: str, member_id: str | None) -> UpstreamCall:
        headers = {k: v for k, v in request.headers.items() if k.lower() not in STRIPPED_REQUEST_HEADERS}
        if member_id is not None:
            headers[MEMBER_ID_HEADER] = member_id
        headers["X-Forwarded-For"] = request.client_ip
        path_and_query = request.path + (f"?{request.query}" if request.query else "")
        return UpstreamCall(self.settings.upstreams[service], request.method, path_and_query, headers, request.body)

    def _preflight(self, request: GatewayRequest, origin: str | None) -> GatewayResponse:
        if not self._origin_allowed(origin):
            return error_response(403, "FORBIDDEN", "허용되지 않은 출처예요")
        allow_headers = _header(request.headers, "access-control-request-headers") or CORS_DEFAULT_ALLOW_HEADERS
        return GatewayResponse(204, [("Access-Control-Allow-Methods", CORS_ALLOW_METHODS),
                                     ("Access-Control-Allow-Headers", allow_headers),
                                     ("Access-Control-Max-Age", str(self.settings.cors_max_age_seconds))])

    def _with_cors(self, response: GatewayResponse, origin: str | None) -> GatewayResponse:
        """허용된 출처에만 CORS 헤더를 붙임(웹 앱 도메인만 허용, HighLevel 8.1.1)."""
        if self._origin_allowed(origin):
            response.headers.append(("Access-Control-Allow-Origin", str(origin)))
            response.headers.append(("Vary", "Origin"))
        return response

    def _origin_allowed(self, origin: str | None) -> bool:
        return origin is not None and origin in self.settings.cors_allowed_origins


def _header(headers: Mapping[str, str], name: str) -> str | None:
    """대소문자 구분 없이 헤더 값을 찾음."""
    lowered = name.lower()
    return next((v for k, v in headers.items() if k.lower() == lowered), None)
