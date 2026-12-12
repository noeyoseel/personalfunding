"""마무리 카드와 funding 공개 요약 값 객체. 금액·계좌·친구 이름 필드는 일부러 없음(NFR-10)."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class CardSaveDecision(Enum):
    """마무리 카드 저장 가능 여부 판단 결과."""

    ALLOWED = "ALLOWED"
    NOT_OWNER = "NOT_OWNER"
    NOT_CLOSED = "NOT_CLOSED"


@dataclass(frozen=True)
class FundingPublicSummary:
    """funding이 share에 알려 주는 공개 요약. 금액·받을 곳 정보가 없음. 멈춤(PAUSED)이면 status 외에는 비어 있음."""

    funding_id: str
    owner_member_id: str | None
    invite_token: str | None
    gift_name: str | None
    photo_key: str | None
    status: str
    applied_rule: str | None


@dataclass(frozen=True)
class ClosingCard:
    """마무리 카드. 문구 본문은 설정값이라 저장하지 않고 문구 ID만 가짐. 초대 토큰은 해시만 가짐."""

    funding_id: str
    owner_member_id: str
    phrase_id: str
    has_extra_line: bool
    photo_key: str | None
    invite_token_hash: str
    saved_at: datetime
