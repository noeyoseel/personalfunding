"""사진·카드 정리에 쓰는 funding 확인 결과와 정리 계획 값 객체."""
from dataclasses import dataclass, field

from .photo import Photo


@dataclass(frozen=True)
class PhotoKeyStatus:
    """사진 키 1개의 funding 쪽 참조 상태."""

    photo_key: str
    referenced: bool  # 살아 있는 펀딩이 참조 중이면 True
    funding_ids: list[str] = field(default_factory=list)
    funding_status: str | None = None
    deleted: bool = False  # 참조하던 펀딩이 삭제·정리됨


@dataclass(frozen=True)
class FundingExistence:
    """펀딩 1개의 존재 여부. 행이 있고 PURGED가 아니면 exists=True."""

    funding_id: str
    exists: bool
    status: str | None = None


@dataclass(frozen=True)
class PhotoKeyStatusResult:
    """funding 일괄 확인 결과."""

    items: list[PhotoKeyStatus] = field(default_factory=list)
    fundings: list[FundingExistence] = field(default_factory=list)


@dataclass(frozen=True)
class CleanupPlan:
    """이번 주기에 지울 카드(펀딩 ID)와 사진."""

    card_funding_ids: list[str]
    photos: list[Photo]
