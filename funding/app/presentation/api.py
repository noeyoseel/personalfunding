"""funding 서비스 FastAPI 진입점. 라우터 · 오류 처리 · 공통 응답 헤더 · CORS를 조립함."""

from collections.abc import Callable

from fastapi import FastAPI, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.application.funding_services import FundingServices
from app.application.models import ApiConfig
from app.presentation import funding_api, internal_api, invitation_api
from app.presentation.errors import NO_STORE, register_error_handlers
from app.presentation.invitation_api import INVITATION_PATH_PREFIX, NOINDEX_HEADER, NOINDEX_VALUE
from app.presentation.security import InternalTokenGuard


def _memoize(factory: Callable[[], object]) -> Callable[[], object]:
    """공급자 함수를 최초 호출 때 한 번만 실행하고 결과를 재사용함. /health가 백킹서비스 없이 동작하게 함."""
    cache: list[object] = []

    def provider() -> object:
        """캐시된 값을 반환하고, 없으면 factory로 만들어 담음."""
        if not cache:
            cache.append(factory())
        return cache[0]

    return provider


def create_app(
    services: FundingServices | None = None,
    guard: InternalTokenGuard | None = None,
    config: ApiConfig | None = None,
) -> FastAPI:
    """FastAPI 앱을 생성함.

    인자: services · guard · config를 주면 그대로 쓰고(시험은 가짜 주입), 없으면 bootstrap이 최초 요청 때 조립함.
    반환값: 라우터 31개와 /health가 등록된 FastAPI 앱.
    """
    if config is None:
        from app.bootstrap import load_api_config  # 지연 import: 주입 시 환경변수를 읽지 않음

        config = load_api_config()

    if services is None:
        from app.bootstrap import create_services

        services_provider = _memoize(create_services)
    else:
        services_provider = lambda: services  # noqa: E731
    if guard is None:
        from app.bootstrap import create_internal_guard

        guard_provider = _memoize(create_internal_guard)
    else:
        guard_provider = lambda: guard  # noqa: E731

    def verify_internal_token(request: Request, x_internal_token: str | None = Header(default=None)) -> None:
        """내부 호출 토큰을 검사함(검사기는 최초 호출 때 조립됨)."""
        request.app.state.guard_provider()(x_internal_token)

    app = FastAPI(title="funding", version="0.1.0")
    app.state.services_provider = services_provider
    app.state.guard_provider = guard_provider
    register_error_handlers(app)

    @app.middleware("http")
    async def no_store(request: Request, call_next: Callable) -> Response:  # type: ignore[type-arg]
        """모든 응답에 Cache-Control: no-store를 붙임."""
        response: Response = await call_next(request)
        response.headers["Cache-Control"] = NO_STORE
        if request.url.path.startswith(INVITATION_PATH_PREFIX):  # 오류 응답 포함, 초대 링크 경로는 검색 제외
            response.headers[NOINDEX_HEADER] = NOINDEX_VALUE
        return response

    # CORS는 Gateway가 맡는 것이 원칙이나 로컬 직접 호출용으로 설정된 Origin만 허용함(dev-plan 10-3)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(funding_api.router)
    app.include_router(invitation_api.router)
    app.include_router(internal_api.create_internal_router(verify_internal_token))

    @app.get("/health")
    def health() -> dict[str, str]:
        """기동 확인용 헬스체크. 백킹서비스 연결 여부는 확인하지 않음."""
        return {"status": "UP"}

    return app
