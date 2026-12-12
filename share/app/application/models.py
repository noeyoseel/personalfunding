"""share 서비스 요청·응답·오류 모델(DTO)과 공통 규약."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ShareError(Exception):
    """계층 공통 오류. 오류 코드·메시지·HTTP 상태를 함께 담음.

    오류 코드: UNAUTHORIZED · INTERNAL_TOKEN_INVALID(401), FORBIDDEN(403), FUNDING_NOT_FOUND ·
    CLOSING_CARD_NOT_FOUND(404), FUNDING_NOT_CLOSED(409), PHOTO_TOO_LARGE(413), UNSUPPORTED_MEDIA_TYPE(415),
    VALIDATION_FAILED · INVALID_SHARE_EVENT · INVALID_PHOTO_REQUEST · INVALID_PHRASE · INVALID_PHOTO_KEY ·
    UNSUPPORTED_PHOTO(422), FUNDING_UNAVAILABLE(503)
    """

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code, self.message, self.status_code = code, message, status_code


class FundingUnavailableError(Exception):
    """funding 호출 실패(시간 초과·재시도 뒤에도 오류) 신호. 서비스가 흐름별로 대체 동작을 정함."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class StorageError(Exception):
    """사진 객체 저장소 호출 실패 신호."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ApiConfig(BaseModel):
    """API 진입점 설정. bootstrap이 환경변수에서 읽어 presentation에 전달함."""

    cors_allowed_origins: list[str] = Field(default_factory=list)  # 허용 Origin 목록, 비어 있으면 CORS 미허용
    log_level: str = "INFO"


class CamelModel(BaseModel):
    """API 설계서의 camelCase 속성명과 Python snake_case 필드를 연결하는 공통 기반 모델."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ErrorDetail(CamelModel):
    """필드 단위 오류 상세."""

    field: str
    reason: str


class ErrorResponse(CamelModel):
    """공통 오류 응답 본문. API 설계서의 ErrorResponse와 필드를 일치시킴."""

    code: str
    message: str
    details: list[ErrorDetail] | None = None


@dataclass(frozen=True)
class ActivityLogEntry:
    """측정 기록 1줄. 회원 ID·이름·연락처·계좌번호·링크는 담지 않음(NFR-21)."""

    event_name: str  # share_sent | closing_card_saved
    occurred_at: datetime
    funding_id: str | None = None
    step: str | None = None
    choice: str | None = None
    amount: Decimal | None = None  # share는 항상 None(funding 기록과 형식을 맞추려고 둠)


class ShareType(Enum):
    """공유 종류. INVITE=초대, INVITE_DELEGATE=대신 알리기, CLOSING_CARD=마무리 카드."""

    INVITE = "INVITE"
    INVITE_DELEGATE = "INVITE_DELEGATE"
    CLOSING_CARD = "CLOSING_CARD"


class ShareChannel(Enum):
    """공유 통로."""

    KAKAO = "KAKAO"
    SMS = "SMS"
    LINK_COPY = "LINK_COPY"
    NATIVE_SHARE = "NATIVE_SHARE"


class InviteMessage(CamelModel):
    """미리 써 둔 초대 문구 1개."""

    message_id: str
    kind: str = Field(description="INVITE=직접 초대, INVITE_DELEGATE=대신 알려 줄래? 부탁")
    text: str
    fixed_line: str = Field(description="모든 문구에 붙는 고정 한 줄(뺄 수 없음)")


class InviteMessageListResponse(CamelModel):
    """초대 문구 목록."""

    occasion: str
    messages: list[InviteMessage]


class ClosingCardPhrase(CamelModel):
    """미리 써 둔 고마움 인사 문구 1개."""

    phrase_id: str
    text: str


class ClosingCardPhraseListResponse(CamelModel):
    """인사 문구 목록."""

    phrases: list[ClosingCardPhrase]


class ShareEventRequest(CamelModel):
    """공유 기록 요청. share_type·channel은 문자열로 받아 서비스가 허용 값을 확인함(허용 밖은 INVALID_SHARE_EVENT)."""

    funding_id: UUID
    share_type: str
    channel: str


class PhotoUploadResponse(CamelModel):
    """사진 올리기 결과."""

    photo_key: str
    url: str
    width: int
    height: int


class ClosingCardSaveRequest(CamelModel):
    """마무리 카드 저장 요청."""

    phrase_id: str = Field(min_length=1, max_length=20, description="고른 인사 문구 ID")
    photo_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{22,64}$", description="산 물건 사진 키(선택)")


class ClosingCardResponse(CamelModel):
    """마무리 카드. 금액·계좌 정보·친구 이름 필드가 없음(NFR-10)."""

    phrase: str
    extra_line: str | None = None
    photo_url: str | None = None
    survey_url: str


class PhotoCleanupJobResponse(CamelModel):
    """사진 정리 주기 작업 처리 결과."""

    deleted_cards: int
    deleted_photos: int
    failed: int
    skipped: bool


@dataclass(frozen=True)
class PreviewDefaults:
    """기본 카드에 쓰는 서비스 이름·설명·기본 이미지 주소(설정값)."""

    service_name: str
    description: str
    default_image_url: str


@dataclass(frozen=True)
class PhotoCleanupOptions:
    """사진 정리 주기 작업 설정."""

    batch_size: int  # 한 묶음으로 읽는 최대 건수
    unlinked_grace_hours: int  # 연결되지 않은 사진을 지우기 전 유예 시간(24)


@dataclass(frozen=True)
class PhotoUploadLimits:
    """사진 올리기 요청 한도. bootstrap이 설정에서 만들어 presentation에 전달함."""

    max_bytes: int
    allowed_content_types: frozenset[str]
