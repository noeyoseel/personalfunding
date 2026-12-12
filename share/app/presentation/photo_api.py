"""사진 올리기 경로(PhotoRouter). multipart 본문을 받아 크기·형식을 확인한 뒤 서비스에 넘김."""
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, Form, Request, UploadFile
from fastapi.responses import JSONResponse

from app.application.models import ErrorResponse, PhotoUploadResponse, ShareError

from .security import current_member_id

if TYPE_CHECKING:
    from app.container import ShareContainer

MULTIPART_PREFIX = "multipart/form-data"
READ_CHUNK_BYTES = 64 * 1024  # 업로드를 나눠 읽는 크기(상한을 넘으면 거기서 중단)


def create_photo_router(get_container: "Callable[[], ShareContainer]") -> APIRouter:
    """사진 올리기 경로를 가진 라우터를 만듦."""
    router = APIRouter(prefix="/api/v1/share", tags=["Photo"])

    @router.post("/photos", status_code=201, response_model=PhotoUploadResponse,
                 responses={401: {"model": ErrorResponse}, 413: {"model": ErrorResponse},
                            415: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
                 operation_id="uploadPhoto", summary="사진 올리기")
    def upload_photo(request: Request, member_id: Annotated[str, Depends(current_member_id)],
                     file: UploadFile, purpose: Annotated[str, Form()]) -> PhotoUploadResponse | JSONResponse:
        """사진 1장을 올림 (operationId: uploadPhoto).

        방법: Content-Length가 상한을 넘으면 읽기 전에 거절하고, 선언 형식이 허용 목록 밖이면 415,
        본문이 상한을 넘으면 413으로 처리함. 실제 형식 확인은 서비스(사진 처리)가 함.
        """
        container = get_container()
        limits = container.upload_limits
        declared_length = request.headers.get("content-length")
        if declared_length is not None and declared_length.isdigit() and int(declared_length) > limits.max_bytes + 4096:
            raise ShareError("PHOTO_TOO_LARGE", "10MB 이하 사진을 골라 주세요", 413)
        if (file.content_type or "").lower() not in limits.allowed_content_types:
            raise ShareError("UNSUPPORTED_MEDIA_TYPE", "JPG, PNG, HEIC, WEBP 사진만 올릴 수 있어요", 415)
        content = _read_limited(file, limits.max_bytes)
        return container.photo_service.upload_photo(member_id, purpose, content)

    return router


def _read_limited(file: UploadFile, max_bytes: int) -> bytes:
    """업로드 파일을 나눠 읽고 상한을 넘으면 PHOTO_TOO_LARGE(413)를 발생시킴."""
    chunks: list[bytes] = []
    total = 0
    while chunk := file.file.read(READ_CHUNK_BYTES):
        total += len(chunk)
        if total > max_bytes:
            raise ShareError("PHOTO_TOO_LARGE", "10MB 이하 사진을 골라 주세요", 413)
        chunks.append(chunk)
    return b"".join(chunks)
