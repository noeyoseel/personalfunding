"""표현 계층 헬스체크 · 공통 응답 규칙 시험."""

from tests.fakes import OWNER, World


def test_health_returns_up_without_backing_services():
    """백킹서비스 없이 /health가 UP을 돌려주고 no-store 헤더가 붙음."""
    from fastapi.testclient import TestClient

    from app.application.models import ApiConfig
    from app.presentation.api import create_app

    app = create_app(object(), object(), ApiConfig())  # type: ignore[arg-type]  # 서비스를 건드리지 않는 경로
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "UP"}
    assert response.headers["cache-control"] == "no-store"


def test_missing_member_header_is_401(world: World):
    """주인공 헤더가 없으면 401 UNAUTHORIZED, UUID가 아니어도 401임."""
    assert world.client.get("/api/v1/fundings/x").json()["code"] == "UNAUTHORIZED"
    response = world.client.get("/api/v1/fundings/x", headers={"X-Member-Id": "not-uuid"})
    assert response.status_code == 401


def test_validation_error_does_not_echo_input(world: World):
    """입력 형식 오류는 422 VALIDATION_FAILED이며 보낸 값을 되돌려 주지 않음."""
    response = world.client.post(
        "/api/v1/fundings", headers=world.owner(), json={"occasion": "WEDDING", "ownerNickname": "비밀별명"}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert "비밀별명" not in response.text and "WEDDING" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_unexpected_error_is_500_without_internals(world: World):
    """예기치 못한 오류는 500이며 내부 내용을 담지 않음."""
    world.services.query.get_owner_funding = lambda *a, **k: 1 / 0  # type: ignore[method-assign,assignment]
    response = world.client.get(f"/api/v1/fundings/{OWNER}", headers=world.owner())
    assert response.status_code == 500
    assert "division" not in response.text


def test_routes_match_api_spec_except_excluded_operation(world: World):
    """구현한 경로가 docs/design/api/funding-api.yaml 과 같음. 제외 대상은 owner-contribution(FUND-080) 하나뿐.

    명세 반영 전인 listMyFundings(D-09)는 구현에만 있어도 통과시킴.
    """
    import re
    from pathlib import Path

    import yaml

    spec_file = Path(__file__).resolve().parents[2] / "docs" / "design" / "api" / "funding-api.yaml"
    spec = yaml.safe_load(spec_file.read_text(encoding="utf-8"))

    def normalize(path: str) -> str:
        return re.sub(r"\{[^}]+\}", "{}", path)

    wanted = {(m.upper(), normalize(p)) for p, ops in spec["paths"].items() for m in ops if m != "parameters"}
    implemented = {
        (m.upper(), normalize(p)) for p, ops in world.app.openapi()["paths"].items() for m in ops if p != "/health"
    }
    # 명세 반영을 기다리는 구현(아키가 yaml에 넣으면 자동으로 빈 차이가 됨). D-09 listMyFundings
    pending_in_spec = {("GET", "/api/v1/fundings")}
    assert wanted - implemented == {("PUT", "/api/v1/fundings/{}/owner-contribution")}
    assert implemented - wanted <= pending_in_spec
    assert len(implemented) == 31
