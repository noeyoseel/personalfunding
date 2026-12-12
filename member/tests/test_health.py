"""헬스체크와 응답 헤더 테스트."""
from fastapi.testclient import TestClient

from app.application.models import ApiConfig
from app.presentation.api import create_app


def test_health_returns_up_without_backing_services():
    """환경변수·백킹서비스 없이 /health가 UP을 반환함."""
    response = TestClient(create_app(config=ApiConfig())).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


def test_every_response_is_no_store():
    """모든 응답에 Cache-Control: no-store가 붙음."""
    response = TestClient(create_app(config=ApiConfig())).get("/health")
    assert response.headers["cache-control"] == "no-store"
