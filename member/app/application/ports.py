"""member 서비스 포트(Protocol + abstractmethod). 구현체는 바깥 계층이 제공함."""
from abc import abstractmethod
from datetime import datetime
from typing import Protocol

from app.domain.member import ActiveFundingSummary, IssuedToken, KakaoUserProfile, Member, PendingDeletion


class KakaoAuthPort(Protocol):
    """카카오 로그인 사용자 확인과 앱 연결 끊기 계약."""

    @abstractmethod
    def fetch_user_profile(self, auth_code: str, redirect_uri: str) -> KakaoUserProfile:
        """인가 코드로 카카오 사용자 정보를 가져옴.

        인자: redirect_uri는 허용 목록 확인을 통과한 값만 전달함.
        반환값: 카카오 회원 번호와 닉네임(동의하지 않았으면 None)임.
        예외: 인가 코드 무효·만료는 MemberError("INVALID_AUTH_CODE", 400),
              재시도 뒤에도 시간 초과·5xx이면 MemberError("KAKAO_UNAVAILABLE", 503)임.
        부수효과: 카카오 호출 2회(토큰 교환, 사용자 정보). 카카오 토큰은 저장하지 않음.
        """

    @abstractmethod
    def unlink(self, kakao_member_no: str) -> bool:
        """카카오 앱 연결을 끊음(최선 노력).

        반환값: 성공 True, 실패 False. 예외를 내지 않음.
        부수효과: 카카오에 연결 끊기 요청.
        """


class MemberRepositoryPort(Protocol):
    """회원을 영속 저장소에서 조회·저장·삭제하는 계약."""

    @abstractmethod
    def find_by_kakao_member_no(self, kakao_member_no: str) -> Member | None:
        """카카오 회원 번호로 회원 1건을 조회함. 없으면 None. 읽기 전용."""

    @abstractmethod
    def find_by_id(self, member_id: str) -> Member | None:
        """회원 ID로 회원 1건을 조회함. 없으면 None. 읽기 전용."""

    @abstractmethod
    def add(self, member: Member) -> Member:
        """회원 1건을 추가함.

        반환값: 저장된 회원. 동시 첫 로그인으로 카카오 회원 번호가 겹치면 이미 있는 회원을 돌려줌(멱등).
        부수효과: 저장소에 회원 1건 기록.
        """

    @abstractmethod
    def update_login(self, member_id: str, nickname: str, logged_in_at: datetime) -> None:
        """닉네임과 마지막 로그인 시각을 수정함. 대상이 없으면 아무 일도 하지 않음."""

    @abstractmethod
    def delete(self, member_id: str) -> None:
        """회원 1건을 지움. 없어도 오류 없음.

        전제: 탈퇴 트랜잭션(UnitOfWorkPort) 안에서 호출함.
        """


class PendingDeletionRepositoryPort(Protocol):
    """탈퇴 회원의 funding 데이터 삭제 대기 기록 계약."""

    @abstractmethod
    def add(self, member_id: str, requested_at: datetime) -> None:
        """삭제 대기 1건을 추가함(시도 횟수 0). 이미 있으면 무시함."""

    @abstractmethod
    def lock_oldest(self, limit: int) -> list[PendingDeletion]:
        """요청 시각이 오래된 순으로 최대 limit건을 읽고 행을 잠금.

        부수효과: 다른 실행이 잠근 행은 건너뜀. 잠금은 호출한 트랜잭션이 끝날 때까지 유지됨.
        """

    @abstractmethod
    def remove(self, member_id: str) -> None:
        """삭제 대기 1건을 지움. 없어도 오류 없음."""

    @abstractmethod
    def record_failure(self, member_id: str, failed_at: datetime) -> int:
        """시도 횟수를 1 올리고 마지막 실패 시각을 기록함.

        반환값: 올라간 뒤의 시도 횟수. 대상이 없으면 0임.
        """

    @abstractmethod
    def count(self) -> int:
        """남은 삭제 대기 건수를 셈. 읽기 전용."""


class TokenIssuerPort(Protocol):
    """자체 토큰 발급 계약. 갱신 토큰은 없음."""

    @abstractmethod
    def issue(self, member_id: str) -> IssuedToken:
        """회원 ID(sub)로 자체 토큰을 발급함. 닉네임·카카오 회원 번호는 토큰에 넣지 않음."""


class FundingClientPort(Protocol):
    """funding 내부 API 호출 계약(S1-a, S1-b). 시간 제한 2초, 재시도 1회는 구현체가 지킴."""

    @abstractmethod
    def find_active_funding(self, member_id: str) -> ActiveFundingSummary:
        """주인공의 진행 중 펀딩 요약을 조회함(S1-a).

        예외: 재시도 뒤에도 실패하면 FundingUnavailableError임.
        """

    @abstractmethod
    def delete_member_fundings(self, member_id: str) -> int:
        """회원의 펀딩 데이터 삭제를 요청함(S1-b). funding 쪽은 멱등임.

        반환값: 삭제된 펀딩 수(이미 지워졌으면 0).
        예외: 재시도 뒤에도 실패하면 FundingUnavailableError임.
        """


class UnitOfWorkPort(Protocol):
    """여러 저장소 변경을 한 트랜잭션으로 묶는 계약."""

    @abstractmethod
    def begin(self) -> None:
        """트랜잭션을 시작함. 이후 저장소 호출은 같은 트랜잭션에 참여함."""

    @abstractmethod
    def commit(self) -> None:
        """트랜잭션을 확정함. 실패하면 예외를 전파함."""

    @abstractmethod
    def rollback(self) -> None:
        """트랜잭션을 되돌림. 반복 호출해도 오류 없음."""


class ClockPort(Protocol):
    """현재 UTC 시각 계약."""

    @abstractmethod
    def now(self) -> datetime:
        """현재 UTC 시각(타임존 포함)을 반환함. 예외·부수효과 없음."""
