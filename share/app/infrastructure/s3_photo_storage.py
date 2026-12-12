"""사진 객체 저장소 어댑터(Amazon S3, EXT-04). 로컬은 LocalStack."""
from collections.abc import Callable
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.application.models import StorageError
from app.application.ports import PhotoStoragePort

CACHE_CONTROL = "public, max-age=86400"  # 사진 캐시 최대 1일(키가 바뀌지 않는 객체라 길게 둠, CDN 무효화 주기와 맞춤)


class S3PhotoStorage(PhotoStoragePort):
    """PhotoStoragePort를 S3 객체 1개 쓰기·지우기로 구현함.

    시간 제한과 SDK 재시도는 client_factory가 만든 boto3 클라이언트 설정이 맡음.
    버킷은 목록 조회가 막혀 있고 키는 추측할 수 없음(NFR-12).
    """

    def __init__(self, bucket: str, cdn_base_url: str, timeout_seconds: float, client_factory: Callable[[], Any]):
        self.bucket, self.cdn_base_url = bucket, cdn_base_url.rstrip("/")
        self.timeout_seconds, self.client_factory = timeout_seconds, client_factory

    def put(self, storage_path: str, content: bytes, content_type: str) -> None:
        """객체 1개를 씀. 실패하면 StorageError(원인 종류만 담음)."""
        try:
            self.client_factory().put_object(Bucket=self.bucket, Key=storage_path, Body=content,
                                             ContentType=content_type, CacheControl=CACHE_CONTROL)
        except (BotoCoreError, ClientError) as error:
            raise StorageError(type(error).__name__) from error

    def delete(self, storage_path: str) -> None:
        """객체 1개를 지움. S3는 없는 키 삭제도 성공으로 응답함. 실패하면 StorageError."""
        try:
            self.client_factory().delete_object(Bucket=self.bucket, Key=storage_path)
        except (BotoCoreError, ClientError) as error:
            raise StorageError(type(error).__name__) from error

    def public_url(self, storage_path: str) -> str:
        """저장 경로를 CDN 주소로 바꿈."""
        return f"{self.cdn_base_url}/{storage_path}"
