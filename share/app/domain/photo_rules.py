"""사진 업무 규칙."""
import re
import secrets
from datetime import datetime

from .photo import Photo, PhotoPurpose, ProcessedImage

PHOTO_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{22,64}$")  # share-api 사진 키 형식(데이터 설계서 CHECK와 같음)
PHOTO_KEY_BYTES = 24  # 무작위 192비트(요구 128비트 이상). URL 안전 문자열로 32자가 됨


def new_photo_key() -> str:
    """추측할 수 없는 사진 키를 만듦(암호학적 난수, URL 안전 문자열)."""
    return secrets.token_urlsafe(PHOTO_KEY_BYTES)


def is_valid_photo_key(photo_key: str) -> bool:
    """사진 키 형식(영문·숫자·-·_ 22 ~ 64자)이면 True."""
    return PHOTO_KEY_PATTERN.fullmatch(photo_key) is not None


def storage_path_for(photo_key: str) -> str:
    """사진 키로 객체 저장 경로 photos/{photo_key}.jpg를 계산함. funding이 돌려준 키도 같은 규칙을 씀."""
    return f"photos/{photo_key}.jpg"


def new_photo(member_id: str, purpose: PhotoPurpose, image: ProcessedImage, now: datetime) -> Photo:
    """업로드된 사진의 메타를 만듦. 업로드 시각은 now이고 아직 어디에도 연결되지 않음."""
    photo_key = new_photo_key()
    return Photo(
        photo_key=photo_key,
        storage_path=storage_path_for(photo_key),
        owner_member_id=member_id,
        purpose=purpose,
        width=image.width,
        height=image.height,
        byte_size=image.byte_size,
        uploaded_at=now,
    )


def is_usable_for_card(photo: Photo | None, member_id: str) -> bool:
    """마무리 카드에 붙일 수 있는 사진이면 True: 있음 + 올린 회원 일치 + 용도 PURCHASE."""
    return photo is not None and photo.owner_member_id == member_id and photo.purpose is PhotoPurpose.PURCHASE
