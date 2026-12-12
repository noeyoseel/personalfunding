"""오류 응답 변환: 모든 오류를 {code, message, missingFields?} 본문으로 통일하고 입력 값을 되돌려 주지 않음."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.models import MESSAGE_BY_CODE, STATUS_BY_CODE, ErrorResponse, FundingError
from app.application.ports import StorageError

logger = logging.getLogger(__name__)

NO_STORE = "no-store"  # 모든 API 응답은 캐시하지 않음(개인 값 · 토큰 보호)
NO_STORE = "no-store"  # 모든 API 응답은 캐시하지 않음(개인 값 · 토큰 보호)
INTERNAL_ERROR_CODE = "INTERNAL_ERROR"  # API 명세 오류 코드표 밖의 예기치 못한 서버 오류(500)


def error_response(status_code: int, body: ErrorResponse) -> JSONResponse:
    """오류 본문을 JSON 응답으로 만듦(camelCase, 값이 없는 필드는 뺌)."""
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(by_alias=True, exclude_none=True, mode="json"),
        headers={"Cache-Control": NO_STORE},
    )


def register_error_handlers(app: FastAPI) -> None:
    """앱에 오류 처리기를 등록함."""

    @app.exception_handler(FundingError)
    async def handle_funding_error(_request: Request, error: FundingError) -> JSONResponse:
        """업무 오류를 코드에 맞는 HTTP 상태로 돌려줌."""
        return error_response(
            error.status_code,
            ErrorResponse(code=error.code, message=error.message, missing_fields=error.missing_fields),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        """입력 형식 오류를 422 VALIDATION_FAILED로 돌려줌. 입력 값 · 필드 이름은 되돌리지 않음."""
        return error_response(
            STATUS_BY_CODE["VALIDATION_FAILED"],
            ErrorResponse(code="VALIDATION_FAILED", message=MESSAGE_BY_CODE["VALIDATION_FAILED"]),
        )

    @app.exception_handler(StorageError)
    async def handle_storage_error(_request: Request, error: StorageError) -> JSONResponse:
        """저장소 · 설정 · 암호화 서비스 오류를 503 SAVE_FAILED로 돌려줌. 원인은 로그에만 남김."""
        logger.error("저장 실패: %s", error)
        return error_response(
            STATUS_BY_CODE["SAVE_FAILED"], ErrorResponse(code="SAVE_FAILED", message=MESSAGE_BY_CODE["SAVE_FAILED"])
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, error: Exception) -> JSONResponse:
        """예기치 못한 오류를 500으로 돌려줌. 내부 내용은 응답에 담지 않음."""
        logger.exception("처리되지 않은 오류: %s", type(error).__name__)
        return error_response(500, ErrorResponse(code=INTERNAL_ERROR_CODE, message="잠시 후 다시 시도해 주세요"))
