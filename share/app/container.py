"""share 서비스 조립 결과 묶음. 서비스와 진입점 보조 객체를 한 곳에 모아 presentation에 전달함."""
from dataclasses import dataclass

from app.application.models import PhotoCleanupOptions, PhotoUploadLimits
from app.application.services import (
    ClosingCardService,
    MessageService,
    PhotoCleanupService,
    PhotoService,
    PreviewService,
    ShareEventService,
)
from app.presentation.security import InternalTokenGuard


@dataclass(frozen=True)
class ShareContainer:
    """bootstrap이 만든 서비스·보조 객체 묶음."""

    message_service: MessageService
    share_event_service: ShareEventService
    preview_service: PreviewService
    photo_service: PhotoService
    closing_card_service: ClosingCardService
    photo_cleanup_service: PhotoCleanupService
    internal_guard: InternalTokenGuard
    cleanup_options: PhotoCleanupOptions
    upload_limits: PhotoUploadLimits
