"""경로 분배 · 인증 필요 여부 · 요청 횟수 제한 규칙. 기준은 api/*.yaml의 경로와 security, cache-db-design 3.1(RL-01 ~ RL-04)."""
import re
from dataclasses import dataclass

# 경로 접두 -> 서비스. 내부 경로(/internal)는 Gateway를 거치지 않으므로 여기에 없음(조회되지 않으면 404)
SERVICE_BY_PREFIX = (
    ("/api/v1/members", "member"),
    ("/api/v1/fundings", "funding"),
    ("/api/v1/invitations", "funding"),
    ("/api/v1/share", "share"),
)

# 인증이 없는 공개 경로(명세 security: []). 여기에 없는 /api/v1 경로는 모두 Bearer JWT가 필요함(기본 거절)
PUBLIC_ROUTES = (
    ("POST", re.compile(r"^/api/v1/members/auth/kakao$")),  # 로그인
    (None, re.compile(r"^/api/v1/invitations/")),  # 친구 경로 7개(초대 토큰 + 수정 토큰)
    ("GET", re.compile(r"^/api/v1/share/previews/[^/]+$")),  # 링크 미리보기
    ("GET", re.compile(r"^/api/v1/share/invitations/[^/]+/closing-card$")),  # 마무리 카드 조회
)

WINDOW_SECONDS = 300  # 모든 규칙의 평가 창 5분


@dataclass(frozen=True)
class RateRule:
    """요청 횟수 제한 규칙. per_path가 참이면 IP + URI 경로, 아니면 IP 단위로 센다."""

    rule_id: str
    method: str
    pattern: re.Pattern[str]
    limit: int
    per_path: bool


RATE_RULES = (
    RateRule("rl01", "GET", re.compile(r"^/api/v1/invitations/[^/]+/receiver$"), 10, True),  # 받을 곳 열람
    RateRule("rl02", "POST", re.compile(r"^/api/v1/invitations/[^/]+/reports$"), 20, True),  # 보냈어요 신고
    RateRule("rl02", "PATCH", re.compile(r"^/api/v1/invitations/[^/]+/reports/[^/]+$"), 20, True),  # 신고 수정
    RateRule("rl03", "POST", re.compile(r"^/api/v1/share/photos$"), 20, False),  # 사진 올리기
    RateRule("rl04", "POST", re.compile(r"^/api/v1/members/auth/kakao$"), 30, False),  # 카카오 로그인
)

INVITATION_PATH = re.compile(r"(/api/v1/invitations/)[^/]+")


@dataclass(frozen=True)
class Route:
    """경로 분배 결과."""

    service: str
    requires_auth: bool
    rate_rule: RateRule | None


def resolve(method: str, path: str) -> Route | None:
    """메서드와 경로로 대상 서비스 · 인증 필요 여부 · 횟수 제한 규칙을 정함. 모르는 경로는 None."""
    service = next((name for prefix, name in SERVICE_BY_PREFIX if path == prefix or path.startswith(prefix + "/")), None)
    if service is None:
        return None
    is_public = any(m in (None, method) and pattern.search(path) for m, pattern in PUBLIC_ROUTES)
    rule = next((r for r in RATE_RULES if r.method == method and r.pattern.fullmatch(path)), None)
    return Route(service=service, requires_auth=not is_public, rate_rule=rule)


def mask_path(path: str) -> str:
    """초대 토큰은 받을 곳 화면의 열쇠이므로 로그에는 {token}으로 가려서 남김(NFR-12)."""
    return INVITATION_PATH.sub(r"\1{token}", path)
