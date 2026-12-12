"""오류 → 공통 오류 응답 변환. 422 응답에는 입력값을 되울리지 않음."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.models import ErrorDetail, ErrorResponse, MemberError


def register_error_handlers(app: FastAPI, validation_code: str) -> None:
    """서비스 오류와 요청 검증 오류 처리기를 앱에 등록함."""

    @app.exception_handler(MemberError)
    async def _service_error(request: Request, exc: MemberError) -> JSONResponse:
        return handle_service_error(request, exc)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return handle_validation_error(request, exc, validation_code)


def handle_service_error(request: Request, exc: MemberError) -> JSONResponse:
    """MemberError를 상태 코드와 공통 오류 본문으로 바꿈."""
    body = ErrorResponse(code=exc.code, message=exc.message).model_dump(by_alias=True, exclude_none=True)
    return JSONResponse(status_code=exc.status_code, content=body)


def handle_validation_error(request: Request, exc: RequestValidationError, validation_code: str) -> JSONResponse:
    """요청 검증 실패를 422와 필드별 상세로 바꿈. 사유는 고정 문구만 쓰고 입력값은 담지 않음."""
    details = [
        ErrorDetail(field=str(error["loc"][-1]) if error["loc"] else "body",
                    reason="필수 값" if error["type"] == "missing" else "형식 오류")
        for error in exc.errors()
    ]
    body = ErrorResponse(code=validation_code, message="입력값을 확인해 주세요", details=details)
    return JSONResponse(status_code=422, content=body.model_dump(by_alias=True, exclude_none=True))
