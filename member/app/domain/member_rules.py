"""member 업무 규칙. 입출력 없이 같은 입력이면 같은 결과를 내는 순수 함수 모음."""
import uuid
from datetime import datetime

from .member import ActiveFundingSummary, KakaoUserProfile, Member, NextRoute

NICKNAME_MAX_LENGTH = 100  # member.member.nickname 컬럼 길이(VARCHAR(100)). 넘으면 자름


def has_nickname(profile: KakaoUserProfile) -> bool:
    """닉네임이 있고 공백만이 아니면 True. 없으면 동의 항목 누락으로 봄."""
    return profile.nickname is not None and profile.nickname.strip() != ""


def new_member(profile: KakaoUserProfile, now: datetime) -> Member:
    """처음 로그인한 카카오 사용자로 신규 회원을 만듦.

    방법: 회원 ID는 무작위 UUID, 가입 시각과 마지막 로그인 시각은 now(UTC)로 같게 둠.
    전제: has_nickname을 통과한 프로필만 받음.
    """
    return Member(
        member_id=str(uuid.uuid4()),
        kakao_member_no=profile.kakao_member_no,
        nickname=normalize_nickname(profile.nickname or ""),
        joined_at=now,
        last_login_at=now,
    )


def normalize_nickname(nickname: str) -> str:
    """닉네임 앞뒤 공백을 지우고 저장 가능한 길이로 자름."""
    return nickname.strip()[:NICKNAME_MAX_LENGTH]


def decide_next_route(summary: ActiveFundingSummary | None) -> NextRoute:
    """funding 요약으로 로그인 뒤 이동 화면을 정함.

    반환값: 요약이 없으면(조회 실패) GIFT_CREATE. 요약의 이동 값이 알 수 없는 값이어도 GIFT_CREATE임.
    """
    if summary is None:
        return NextRoute.GIFT_CREATE
    try:
        return NextRoute(summary.funding_route)
    except ValueError:
        return NextRoute.GIFT_CREATE


def needs_delay_alert(attempt_count: int, alert_threshold: int) -> bool:
    """삭제 시도 횟수가 알림 기준 이상이면 True. 기준은 설정값(12회, 약 1시간)임."""
    return attempt_count >= alert_threshold
