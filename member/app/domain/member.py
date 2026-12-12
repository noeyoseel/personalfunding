"""member 서비스 엔티티와 값 객체. 저장소 기술과 무관한 업무 표현임."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class NextRoute(Enum):
    """로그인 뒤 이동할 화면. funding 내부 API의 nextRoute 값과 이름이 같음."""

    FUNDING_HOME = "FUNDING_HOME"
    CLOSED_CORRECTION = "CLOSED_CORRECTION"
    GIFT_CREATE = "GIFT_CREATE"


@dataclass(frozen=True)
class Member:
    """회원 엔티티. 개인정보(카카오 회원 번호·닉네임)를 가지므로 로그에 남기지 않음."""

    member_id: str
    kakao_member_no: str
    nickname: str
    joined_at: datetime
    last_login_at: datetime


@dataclass(frozen=True)
class KakaoUserProfile:
    """카카오가 돌려준 사용자 정보. 호출 안에서만 쓰고 저장하지 않음."""

    kakao_member_no: str
    nickname: str | None


@dataclass(frozen=True)
class ActiveFundingSummary:
    """funding이 알려 준 주인공의 진행 중 펀딩 요약(내부 API ActiveFundingResponse를 옮긴 값)."""

    funding_id: str | None
    status: str | None
    funding_route: str  # FUNDING_HOME | CLOSED_CORRECTION | GIFT_CREATE, funding 값 그대로


@dataclass(frozen=True)
class IssuedToken:
    """발급된 자체 토큰. 서버에 저장하지 않음."""

    access_token: str
    token_type: str
    expires_in: int  # 만료까지 남은 초


@dataclass(frozen=True)
class PendingDeletion:
    """탈퇴한 회원의 funding 데이터 삭제 대기 기록. 회원 ID만 가지며 개인정보가 없음."""

    member_id: str
    requested_at: datetime
    attempt_count: int
    last_failed_at: datetime | None
