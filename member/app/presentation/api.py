"""member 서비스 FastAPI 진입점. 요청 변환·서비스 호출·오류 응답만 담당함."""
import logging
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.application.models import ApiConfig

from .auth_api import create_auth_router
from .error_handlers import register_error_handlers
from .job_api import create_job_router
from .member_api import create_member_router
from .response_headers import add_no_store_header

if TYPE_CHECKING:
    from app.container import MemberContainer

VALIDATION_ERROR_CODE = "VALIDATION_FAILED"  # 요청 검증 실패 오류 코드(API 설계서 공통 코드)


def create_app(container: "MemberContainer | None" = None, config: ApiConfig | None = None) -> FastAPI:
    """FastAPI 앱을 생성함.

    인자: container·config를 주입하면 그대로 사용하고, 없으면 bootstrap으로 조립함(테스트는 가짜 주입).
    반환값: 경로·오류 처리기·no-store 미들웨어·CORS가 등록된 FastAPI 앱임.
    """
    if config is None:
        from app.bootstrap import load_api_config  # 지연 import: 주입 시 환경변수를 읽지 않음

        config = load_api_config()
    logging.basicConfig(level=config.log_level)

    app = FastAPI(title="member", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_allowed_origins,  # CORS_ALLOWED_ORIGINS, 하드코딩 금지
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(add_no_store_header)
    register_error_handlers(app, VALIDATION_ERROR_CODE)
    cached_container = container

    def get_container() -> "MemberContainer":
        """주입된 컨테이너를 우선 반환하고, 없으면 최초 호출 시 한 번만 조립함."""
        nonlocal cached_container
        if cached_container is None:
            from app.bootstrap import create_container

            cached_container = create_container()
        return cached_container

    app.include_router(create_auth_router(get_container))
    app.include_router(create_member_router(get_container))
    app.include_router(create_job_router(get_container))

    @app.get("/health")
    def health() -> dict[str, str]:
        """기동 확인용 헬스체크. 백킹서비스 연결 여부는 확인하지 않음."""
        return {"status": "UP"}

    return app
