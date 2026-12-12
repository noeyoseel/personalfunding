"""member 서비스 비즈니스 흐름: 카카오 로그인, 회원 탈퇴, 삭제 재요청."""
import logging
from dataclasses import replace
from datetime import datetime

from app.domain import member_rules
from app.domain.member import ActiveFundingSummary, KakaoUserProfile, Member, PendingDeletion

from .models import (
    DeletionRetryJobResponse,
    DeletionRetryOptions,
    FundingUnavailableError,
    KakaoLoginRequest,
    KakaoLoginResponse,
    MemberError,
)
from .ports import (
    ClockPort,
    FundingClientPort,
    KakaoAuthPort,
    MemberRepositoryPort,
    PendingDeletionRepositoryPort,
    TokenIssuerPort,
    UnitOfWorkPort,
)

logger = logging.getLogger(__name__)


class AuthService:
    """카카오 로그인, 자체 토큰 발급, 이동 화면 결정을 처리함.

    카카오·저장소·토큰·funding 호출은 생성자로 주입받은 포트에 맡김.
    구현체 생성은 하지 않으며, 조립은 app/bootstrap.py가 담당함.
    """

    def __init__(self, kakao_auth: KakaoAuthPort, members: MemberRepositoryPort, token_issuer: TokenIssuerPort,
                 funding_client: FundingClientPort, clock: ClockPort):
        self.kakao_auth, self.members, self.token_issuer = kakao_auth, members, token_issuer
        self.funding_client, self.clock = funding_client, clock

    def login_with_kakao(self, request: KakaoLoginRequest) -> KakaoLoginResponse:
        """인가 코드로 로그인하고 자체 토큰과 이동 화면을 돌려줌.

        방법: 카카오 사용자 확인 → 닉네임 확인 → 회원 조회·생성 → 토큰 발급 → 진행 중 펀딩 조회 순서임.
        예외: 카카오 오류는 MemberError(INVALID_AUTH_CODE 400 · KAKAO_UNAVAILABLE 503),
              닉네임 동의 누락은 MemberError(NICKNAME_CONSENT_REQUIRED 400)임.
        funding 조회가 실패해도 로그인은 성공하며 이동 화면은 GIFT_CREATE임.
        """
        profile = self.kakao_auth.fetch_user_profile(request.code, request.redirect_uri)
        if not member_rules.has_nickname(profile):
            raise MemberError("NICKNAME_CONSENT_REQUIRED", "닉네임은 친구 화면에 주인공 이름으로 보여요", 400)
        member = self._find_or_create_member(profile, self.clock.now())
        token = self.token_issuer.issue(member.member_id)
        summary = self._lookup_active_funding(member.member_id)
        route = member_rules.decide_next_route(summary)
        funding_id = summary.funding_id if summary is not None and route.value != "GIFT_CREATE" else None
        return KakaoLoginResponse(
            access_token=token.access_token,
            token_type=token.token_type,
            expires_in=token.expires_in,
            nickname=member.nickname,
            next_route=route.value,
            funding_id=funding_id,
        )

    def _find_or_create_member(self, profile: KakaoUserProfile, now: datetime) -> Member:
        """회원이 없으면 만들고, 있으면 닉네임·마지막 로그인 시각을 갱신함."""
        existing = self.members.find_by_kakao_member_no(profile.kakao_member_no)
        if existing is None:
            return self.members.add(member_rules.new_member(profile, now))
        nickname = member_rules.normalize_nickname(profile.nickname or "")
        self.members.update_login(existing.member_id, nickname, now)
        return replace(existing, nickname=nickname, last_login_at=now)

    def _lookup_active_funding(self, member_id: str) -> ActiveFundingSummary | None:
        """진행 중 펀딩을 조회함. 실패하면 None을 돌려주고 회원 ID만 경고 로그로 남김."""
        try:
            return self.funding_client.find_active_funding(member_id)
        except FundingUnavailableError:
            logger.warning("진행 중 펀딩 조회 실패, 선물 올리기 화면으로 안내함 member_id=%s", member_id)
            return None


class WithdrawalService:
    """회원 탈퇴를 처리함: 회원 삭제 + 삭제 대기 기록(한 트랜잭션) → funding 삭제 요청 → 카카오 연결 끊기.

    구현체 생성은 하지 않으며, 조립은 app/bootstrap.py가 담당함.
    """

    def __init__(self, members: MemberRepositoryPort, pending_deletions: PendingDeletionRepositoryPort,
                 funding_client: FundingClientPort, kakao_auth: KakaoAuthPort, unit_of_work: UnitOfWorkPort,
                 clock: ClockPort):
        self.members, self.pending_deletions, self.funding_client = members, pending_deletions, funding_client
        self.kakao_auth, self.unit_of_work, self.clock = kakao_auth, unit_of_work, clock

    def withdraw(self, member_id: str) -> None:
        """회원을 탈퇴시킴. 이미 탈퇴했으면 아무 일도 하지 않음(멱등).

        방법: 회원 삭제와 삭제 대기 기록을 한 트랜잭션으로 확정한 뒤 funding 삭제를 요청함.
        funding 호출이 실패해도 탈퇴는 성공이며 남은 삭제는 주기 작업이 다시 요청함.
        """
        member = self.members.find_by_id(member_id)
        if member is None:
            return
        kakao_member_no = member.kakao_member_no  # 삭제 뒤 카카오 연결 끊기에 쓰려고 메모리에만 보관함
        self._delete_member_with_pending(member)
        self._request_funding_deletion(member_id)
        self._unlink_kakao(kakao_member_no)

    def _delete_member_with_pending(self, member: Member) -> None:
        """회원 삭제와 삭제 대기 추가를 한 트랜잭션으로 처리함. 실패하면 둘 다 되돌림."""
        self.unit_of_work.begin()
        try:
            self.members.delete(member.member_id)
            self.pending_deletions.add(member.member_id, self.clock.now())
            self.unit_of_work.commit()
        except Exception:
            self.unit_of_work.rollback()
            raise

    def _request_funding_deletion(self, member_id: str) -> None:
        """funding에 삭제를 요청함. 성공하면 대기 기록을 지우고, 실패하면 실패 횟수를 올림."""
        try:
            self.funding_client.delete_member_fundings(member_id)
        except FundingUnavailableError:
            self.pending_deletions.record_failure(member_id, self.clock.now())
            logger.warning("funding 삭제 요청 실패, 주기 작업이 다시 요청함 member_id=%s", member_id)
            return
        self.pending_deletions.remove(member_id)

    def _unlink_kakao(self, kakao_member_no: str) -> None:
        """카카오 앱 연결을 끊음. 실패해도 탈퇴는 완료이므로 경고 로그만 남김."""
        try:
            unlinked = self.kakao_auth.unlink(kakao_member_no)
        except Exception:
            logger.warning("카카오 연결 끊기 중 오류", exc_info=False)
            return
        if not unlinked:
            logger.warning("카카오 연결 끊기 실패, 탈퇴는 완료됨")


class DeletionRetryService:
    """삭제 대기 중인 회원의 funding 데이터 삭제를 다시 요청하는 주기 작업 흐름.

    행 잠금을 처리가 끝날 때까지 유지하려고 UnitOfWorkPort를 주입받음(클래스 설계서에 없던 포트, 결과 문서에 기록).
    """

    def __init__(self, pending_deletions: PendingDeletionRepositoryPort, funding_client: FundingClientPort,
                 unit_of_work: UnitOfWorkPort, clock: ClockPort):
        self.pending_deletions, self.funding_client = pending_deletions, funding_client
        self.unit_of_work, self.clock = unit_of_work, clock

    def retry_pending_deletions(self, options: DeletionRetryOptions) -> DeletionRetryJobResponse:
        """삭제 대기를 오래된 순으로 읽어 funding에 삭제를 다시 요청함.

        방법: 한 트랜잭션 안에서 행을 잠그고 1건씩 처리해, 겹쳐 실행돼도 같은 건을 두 번 처리하지 않음.
        반환값: 성공·실패 건수와 처리 뒤 남은 대기 건수.
        """
        self.unit_of_work.begin()
        try:
            targets = self.pending_deletions.lock_oldest(options.batch_size)
            succeeded = sum(1 for pending in targets if self._retry_one(pending, options))
            remaining = self.pending_deletions.count()
            self.unit_of_work.commit()
        except Exception:
            self.unit_of_work.rollback()
            raise
        return DeletionRetryJobResponse(succeeded=succeeded, failed=len(targets) - succeeded, remaining=remaining)

    def _retry_one(self, pending: PendingDeletion, options: DeletionRetryOptions) -> bool:
        """1건을 처리함. 성공하면 대기 기록을 지우고 True, 실패하면 횟수를 올리고 False."""
        try:
            self.funding_client.delete_member_fundings(pending.member_id)
        except FundingUnavailableError:
            attempts = self.pending_deletions.record_failure(pending.member_id, self.clock.now())
            if member_rules.needs_delay_alert(attempts, options.alert_threshold):
                logger.error("탈퇴 삭제 지연 member_id=%s attempts=%d", pending.member_id, attempts)
            return False
        self.pending_deletions.remove(pending.member_id)
        return True
