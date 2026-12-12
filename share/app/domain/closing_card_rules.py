"""마무리 카드 업무 규칙."""
import hashlib
import re
from datetime import datetime

from .closing_card import CardSaveDecision, ClosingCard, FundingPublicSummary

EXTRA_LINE_SWITCH_GIFT = "모인 만큼에 맞는 선물로 바꿨어요"  # 처리 기준이 "다른 선물로 바꿈"일 때만 붙는 한 줄
SWITCH_GIFT_RULE = "SWITCH_GIFT"  # funding 공개 요약의 appliedRule 값
CLOSED_STATUSES = frozenset({"CLOSED_GOAL", "CLOSED_DEADLINE"})  # 목표 도달 · 마감
INVITE_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{22,64}$")  # share-api InviteToken 형식


def decide_can_save(member_id: str, summary: FundingPublicSummary) -> CardSaveDecision:
    """카드 저장 가능 여부를 판단함.

    방법: 주인공 확인을 먼저 하고(아니면 NOT_OWNER), 그다음 종료 여부를 확인함(아니면 NOT_CLOSED).
    멈춤(PAUSED) 펀딩은 주인공 ID가 오지 않으므로 NOT_OWNER가 됨. "다 받았어요" 확인은 필수가 아님.
    """
    if summary.owner_member_id != member_id:
        return CardSaveDecision.NOT_OWNER
    if summary.status not in CLOSED_STATUSES:
        return CardSaveDecision.NOT_CLOSED
    return CardSaveDecision.ALLOWED


def build_card(member_id: str, summary: FundingPublicSummary, phrase_id: str, photo_key: str | None,
               now: datetime) -> ClosingCard:
    """카드를 만듦. 처리 기준이 SWITCH_GIFT면 추가 한 줄을 켜고, 초대 토큰은 해시만 보관함.

    전제: summary.invite_token이 있어야 함(종료된 펀딩은 항상 가짐).
    """
    if summary.invite_token is None:
        raise ValueError("초대 토큰이 없는 펀딩에는 카드를 만들 수 없음")
    return ClosingCard(
        funding_id=summary.funding_id,
        owner_member_id=member_id,
        phrase_id=phrase_id,
        has_extra_line=summary.applied_rule == SWITCH_GIFT_RULE,
        photo_key=photo_key,
        invite_token_hash=hash_invite_token(summary.invite_token),
        saved_at=now,
    )


def extra_line(card: ClosingCard) -> str | None:
    """카드에 붙일 추가 한 줄. 켜져 있지 않으면 None."""
    return EXTRA_LINE_SWITCH_GIFT if card.has_extra_line else None


def is_valid_invite_token(invite_token: str) -> bool:
    """초대 토큰 형식(영문·숫자·-·_ 22 ~ 64자)이면 True."""
    return INVITE_TOKEN_PATTERN.fullmatch(invite_token) is not None


def hash_invite_token(invite_token: str) -> str:
    """초대 토큰의 SHA-256 16진 문자열(64자). 원문은 저장하지 않고 조회 키로만 씀."""
    return hashlib.sha256(invite_token.encode()).hexdigest()
