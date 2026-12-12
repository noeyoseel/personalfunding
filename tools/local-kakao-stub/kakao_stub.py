"""카카오 서버 대역(로컬 전용). member가 부르는 카카오 API 3개 + 로그인 화면 이동 1개만 흉내 냄.

member의 KAKAO_AUTH_BASE_URL · KAKAO_API_BASE_URL을 이 서버 주소로 바꾸면 member 코드 수정 없이 로그인이 돌아감.
  POST /oauth/token       인가 코드 -> 액세스 토큰(코드 형식: local-{카카오 회원 번호})
  GET  /v2/user/me        액세스 토큰 -> 회원 번호 · 닉네임
  POST /v1/user/unlink    앱 연결 끊기(탈퇴)
  GET  /oauth/authorize   카카오 로그인 화면 대신 바로 redirect_uri?code=...&state=... 로 이동
실제 카카오 계정 · 키와 무관하며, 운영 환경에서는 쓰지 않음(APP_ENV=local 에서만 시작함).
"""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

CODE_PREFIX = "local-"
TOKEN_PREFIX = "stub-access-"
DEFAULT_PORT = 8090
DEFAULT_HOST = "127.0.0.1"
DEFAULT_MEMBER_NO = "test-kakao-0101"  # 시드 회원 101(민지)의 카카오 회원 번호(test-data/seed/01-member.sql)
DEFAULT_NICKNAME = "로컬회원"
LOCAL_ENV = "local"
SEED_PROFILE_PATTERN = re.compile(r"'(test-kakao-\d+)'\s*,\s*'([^']+)'")  # 시드 회원 행의 (카카오 회원 번호, 닉네임)


def load_profiles(seed_file: str) -> dict[str, str]:
    """시드 회원 파일에서 {카카오 회원 번호: 닉네임}을 읽음. 파일이 없으면 빈 표(모두 기본 닉네임).

    member는 로그인할 때마다 카카오가 준 닉네임으로 회원 닉네임을 덮어쓰므로, 대역이 시드 닉네임을 돌려줘야
    시연 계정의 이름이 바뀌지 않음.
    """
    path = Path(seed_file) if seed_file else None
    if path is None or not path.is_file():
        return {}
    return dict(SEED_PROFILE_PATTERN.findall(path.read_text(encoding="utf-8")))


def code_for(member_no: str) -> str:
    """카카오 회원 번호에 대응하는 인가 코드."""
    return f"{CODE_PREFIX}{member_no}"


def member_no_from_code(code: str) -> str | None:
    """인가 코드에서 회원 번호를 꺼냄. 형식이 다르면 None(카카오의 '코드 무효'에 해당)."""
    if code.startswith(CODE_PREFIX) and len(code) > len(CODE_PREFIX):
        return code[len(CODE_PREFIX):]
    return None


def member_no_from_token(token: str) -> str | None:
    """액세스 토큰에서 회원 번호를 꺼냄."""
    if token.startswith(TOKEN_PREFIX) and len(token) > len(TOKEN_PREFIX):
        return token[len(TOKEN_PREFIX):]
    return None


class StubConfig:
    """대역 설정. 허용 리다이렉트 주소는 member의 ALLOWED_REDIRECT_URIS와 같은 값을 씀."""

    def __init__(self, allowed_redirect_uris: tuple[str, ...], default_member_no: str = DEFAULT_MEMBER_NO,
                 nickname: str = DEFAULT_NICKNAME, profiles: dict[str, str] | None = None):
        self.allowed_redirect_uris, self.default_member_no, self.nickname = allowed_redirect_uris, default_member_no, nickname
        self.profiles = profiles or {}

    def nickname_of(self, member_no: str) -> str:
        """회원 번호의 닉네임. 시드에 없는 번호(새 회원)는 기본 닉네임."""
        return self.profiles.get(member_no, self.nickname)


def make_handler(config: StubConfig):
    """설정을 가진 요청 처리기 클래스를 만듦."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json;charset=UTF-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _form(self) -> dict[str, str]:
            length = int(self.headers.get("Content-Length") or 0)
            parsed = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            return {k: v[0] for k, v in parsed.items()}

        def do_POST(self) -> None:
            path = urlsplit(self.path).path
            form = self._form()
            if path == "/oauth/token":
                member_no = member_no_from_code(form.get("code", "")) if form.get("grant_type") == "authorization_code" else None
                if member_no is None:
                    self._json(400, {"error": "invalid_grant", "error_code": "KOE320"})
                else:
                    self._json(200, {"token_type": "bearer", "access_token": TOKEN_PREFIX + member_no, "expires_in": 21599})
            elif path == "/v1/user/unlink":
                if not self.headers.get("Authorization", "").startswith("KakaoAK ") or not form.get("target_id"):
                    self._json(401, {"msg": "invalid admin key or target", "code": -401})
                else:
                    self._json(200, {"id": form["target_id"]})
            else:
                self._json(404, {"msg": "not found", "code": -2})

        def do_GET(self) -> None:
            parts = urlsplit(self.path)
            if parts.path == "/v2/user/me":
                token = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
                member_no = member_no_from_token(token)
                if member_no is None:
                    self._json(401, {"msg": "this access token does not exist", "code": -401})
                else:  # 시드 회원 번호는 'test-kakao-0101' 같은 문자열이라 id를 문자열로 돌려줌(member는 str로 받음)
                    self._json(200, {"id": member_no, "kakao_account": {"profile": {"nickname": config.nickname_of(member_no)}}})
            elif parts.path == "/oauth/authorize":
                self._authorize(parse_qs(parts.query))
            else:
                self._json(404, {"msg": "not found", "code": -2})

        def _authorize(self, query: dict[str, list[str]]) -> None:
            """로그인 화면을 건너뛰고 인가 코드를 붙여 돌려보냄. 허용 목록에 없는 주소로는 보내지 않음."""
            redirect_uri = (query.get("redirect_uri") or [""])[0]
            if redirect_uri not in config.allowed_redirect_uris:
                self._json(400, {"error": "invalid_redirect_uri", "error_code": "KOE006"})
                return
            member_no = (query.get("member") or [config.default_member_no])[0]
            params = {"code": code_for(member_no)}
            if query.get("state"):
                params["state"] = query["state"][0]
            self.send_response(302)
            self.send_header("Location", f"{redirect_uri}?{urlencode(params)}")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args) -> None:  # noqa: A002 - 코드 · 토큰이 주소에 실릴 수 있어 접근 로그를 끔
            return

    return Handler


def main() -> None:
    """환경변수(KAKAO_STUB_PORT · KAKAO_STUB_HOST · ALLOWED_REDIRECT_URIS · KAKAO_STUB_SEED_FILE)로 대역을 띄움."""
    if os.environ.get("APP_ENV", LOCAL_ENV) != LOCAL_ENV:
        sys.exit("카카오 대역은 APP_ENV=local 에서만 시작함")
    redirects = tuple(u.strip() for u in os.environ.get("ALLOWED_REDIRECT_URIS", "").split(",") if u.strip())
    config = StubConfig(redirects, os.environ.get("KAKAO_STUB_DEFAULT_MEMBER_NO", DEFAULT_MEMBER_NO),
                        profiles=load_profiles(os.environ.get("KAKAO_STUB_SEED_FILE", "")))
    server = ThreadingHTTPServer((os.environ.get("KAKAO_STUB_HOST", DEFAULT_HOST),
                                  int(os.environ.get("KAKAO_STUB_PORT", DEFAULT_PORT))), make_handler(config))
    server.daemon_threads = True
    print(f"local-kakao-stub 시작 {server.server_address[0]}:{server.server_address[1]}", flush=True)
    server.serve_forever()
