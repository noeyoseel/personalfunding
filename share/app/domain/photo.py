"""사진 엔티티와 값 객체."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class PhotoPurpose(Enum):
    """사진 용도. GIFT=선물 사진, PURCHASE=산 물건 사진."""

    GIFT = "GIFT"
    PURCHASE = "PURCHASE"


@dataclass(frozen=True)
class ProcessedImage:
    """사진 처리 결과. 메모리 안에서만 다루며 원본은 보관하지 않음."""

    content: bytes
    width: int
    height: int
    byte_size: int


@dataclass(frozen=True)
class Photo:
    """처리된 사진 메타. 파일은 객체 저장소에 있고 funding_id는 마무리 카드에 연결될 때만 채워짐."""

    photo_key: str
    storage_path: str
    owner_member_id: str
    purpose: PhotoPurpose
    width: int
    height: int
    byte_size: int
    uploaded_at: datetime
    funding_id: str | None = None
    linked_at: datetime | None = None
