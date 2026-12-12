"""사진·카드 정리 대상 선별 규칙. 모를 때는 지우지 않는 쪽으로 판단함."""
from datetime import datetime, timedelta

from .cleanup import CleanupPlan, PhotoKeyStatus, PhotoKeyStatusResult
from .photo import Photo, PhotoPurpose


def select_targets(photos: list[Photo], card_funding_ids: list[str], result: PhotoKeyStatusResult, now: datetime,
                   grace_hours: int) -> CleanupPlan:
    """지울 카드와 사진을 고름.

    - 카드: funding 확인 결과에서 exists=False인 펀딩의 카드(탈퇴·보관 기간 정리). 결과에 없는 펀딩의 카드는 남김.
    - 지워지는 카드에 붙은 사진(funding_id가 그 펀딩)은 함께 지움.
    - GIFT 사진: 확인 결과에서 referenced=False이고 업로드 뒤 grace_hours가 지났으면 지움.
      확인 결과에 없는 사진 키는 남김.
    - PURCHASE 사진: 어느 카드에도 연결되지 않았고(funding_id 없음) 업로드 뒤 grace_hours가 지났으면 지움.
    """
    gone = {item.funding_id for item in result.fundings if not item.exists}
    card_ids = [funding_id for funding_id in card_funding_ids if funding_id in gone]
    statuses: dict[str, PhotoKeyStatus] = {item.photo_key: item for item in result.items}
    grace = timedelta(hours=grace_hours)
    targets = [photo for photo in photos if _is_target(photo, statuses, set(card_ids), now - grace)]
    return CleanupPlan(card_funding_ids=card_ids, photos=targets)


def _is_target(photo: Photo, statuses: dict[str, PhotoKeyStatus], deleted_cards: set[str],
               grace_limit: datetime) -> bool:
    """사진 1장이 정리 대상인지 판단함. grace_limit은 이 시각 이전에 올린 사진만 유예가 끝났다는 뜻."""
    if photo.purpose is PhotoPurpose.PURCHASE and photo.funding_id in deleted_cards:
        return True
    if photo.uploaded_at > grace_limit:
        return False
    if photo.purpose is PhotoPurpose.PURCHASE:
        return photo.funding_id is None
    status = statuses.get(photo.photo_key)
    return status is not None and not status.referenced
