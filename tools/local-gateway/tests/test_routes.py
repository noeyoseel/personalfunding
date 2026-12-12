"""라우팅 표가 설계 명세(api/*.yaml)와 어긋나지 않는지 대조함. 명세에 경로가 늘면 이 시험이 알려 줌."""
import re
from pathlib import Path

import pytest

from local_gateway.routes import mask_path, resolve

yaml = pytest.importorskip("yaml")
API_DIR = Path(__file__).resolve().parents[3] / "docs" / "design" / "api"
SERVICE_FILES = {"member": "member-api.yaml", "funding": "funding-api.yaml", "share": "share-api.yaml"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def spec_operations():
    for service, file_name in SERVICE_FILES.items():
        spec = yaml.safe_load((API_DIR / file_name).read_text(encoding="utf-8"))
        for path, operations in spec["paths"].items():
            for method, operation in operations.items():
                if method in HTTP_METHODS:
                    yield service, method.upper(), path, operation.get("security")


OPERATIONS = list(spec_operations())
EXTERNAL = [op for op in OPERATIONS if not op[2].startswith("/internal/")]
INTERNAL = [op for op in OPERATIONS if op[2].startswith("/internal/")]


def concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "abc123", path)


def test_spec_was_loaded():
    # dev-plan 10-3: 보호 20 + 공개 10 + 내부 12. D-09 listMyFundings(보호)가 명세에 들어오면 외부 31
    pending = 0 if ("funding", "GET", "/api/v1/fundings") in {o[:3] for o in EXTERNAL} else 1
    assert len(EXTERNAL) + pending == 31 and len(INTERNAL) == 12


def test_list_my_fundings_route_goes_to_funding_with_auth():
    """D-09 내 펀딩 기록 GET /api/v1/fundings: funding으로 보내고 로그인 필요, 횟수 제한 규칙 없음."""
    route = resolve("GET", "/api/v1/fundings")
    assert route is not None and route.service == "funding"
    assert route.requires_auth is True and route.rate_rule is None


@pytest.mark.parametrize("service,method,path,security", EXTERNAL, ids=[f"{o[1]} {o[2]}" for o in EXTERNAL])
def test_external_route_matches_spec(service, method, path, security):
    route = resolve(method, concrete(path))
    assert route is not None and route.service == service
    assert route.requires_auth == bool(security)  # security가 있으면 Bearer 필요, 없으면 공개


@pytest.mark.parametrize("service,method,path,security", INTERNAL, ids=[f"{o[1]} {o[2]}" for o in INTERNAL])
def test_internal_routes_are_not_exposed(service, method, path, security):
    assert resolve(method, concrete(path)) is None  # 내부 경로는 Gateway를 거치지 않음


def test_unknown_path_is_not_routed():
    assert resolve("GET", "/api/v1/unknown") is None
    assert resolve("GET", "/api/v1/fundingsX") is None


def test_unlisted_api_path_requires_auth_by_default():
    """공개 목록에 없는 경로는 기본 거절(보호) 쪽으로 떨어짐."""
    assert resolve("GET", "/api/v1/fundings/abc/new-thing").requires_auth is True
    assert resolve("GET", "/api/v1/members/other").requires_auth is True


def test_rate_rules_match_design():
    rl01 = resolve("GET", "/api/v1/invitations/tok/receiver").rate_rule
    assert (rl01.rule_id, rl01.limit, rl01.per_path) == ("rl01", 10, True)
    assert resolve("POST", "/api/v1/invitations/tok/reports").rate_rule.rule_id == "rl02"
    assert resolve("PATCH", "/api/v1/invitations/tok/reports/r1").rate_rule.rule_id == "rl02"
    rl03 = resolve("POST", "/api/v1/share/photos").rate_rule
    assert (rl03.rule_id, rl03.limit, rl03.per_path) == ("rl03", 20, False)
    rl04 = resolve("POST", "/api/v1/members/auth/kakao").rate_rule
    assert (rl04.rule_id, rl04.limit, rl04.per_path) == ("rl04", 30, False)
    assert resolve("POST", "/api/v1/invitations/tok/amount-check").rate_rule is None  # WAF 대상 아님(서버 상한으로 막음)


def test_mask_path_hides_invite_token():
    assert mask_path("/api/v1/invitations/secretTok/receiver") == "/api/v1/invitations/{token}/receiver"
    assert mask_path("/api/v1/fundings/1") == "/api/v1/fundings/1"
