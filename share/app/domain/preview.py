"""링크 미리보기 메타 값 객체."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PreviewMeta:
    """링크 미리보기(og 메타)에 쓸 제목·설명·이미지 주소. 금액·계좌·송금 링크·주인공 이름은 담지 않음."""

    title: str
    description: str
    image_url: str
