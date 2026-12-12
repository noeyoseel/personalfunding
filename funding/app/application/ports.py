"""funding 서비스 포트(Protocol + abstractmethod). 구현체는 바깥 계층이 제공하고 bootstrap이 조립함.

모든 저장소 포트의 메서드는 UnitOfWorkPort.transaction() 안에서 호출해야 하며, 같은 트랜잭션의 연결을 공유함.
저장소 기술 오류는 StorageError 또는 RepositoryConflict로 바꿔 올림(서비스는 기술 예외를 알지 못함).
"""

from abc import abstractmethod
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol

from app.application.models import ActivityLogEntry
from app.domain.model import (
    CorrectionRecord,
    Funding,
    OwnerFundingStats,
    PolicyLimits,
    Receiver,
    Report,
    ReportTotals,
)


class StorageError(Exception):
    """저장소 · 설정 저장소 · 암호화 서비스를 쓸 수 없을 때 어댑터가 올리는 오류. API에서는 503 SAVE_FAILED가 됨."""


class RepositoryConflict(StorageError):
    """유일 제약 위반(회원별 진행 중 1건, 작성 중 1건, 초대 토큰 중복, 신고 ID 중복)."""


class FundingRepositoryPort(Protocol):
    """펀딩 저장소 포트. 행 잠금 메서드(*_for_update)는 같은 트랜잭션에서 다른 요청을 기다리게 함."""

    @abstractmethod
    def insert(self, funding: Funding) -> None:
        """새 펀딩을 저장함. 사전조건: funding_id가 새 값임. 예외: 유일 제약 위반 시 RepositoryConflict."""

    @abstractmethod
    def find(self, funding_id: str) -> Funding | None:
        """펀딩을 잠금 없이 읽음. 없으면 None. 부작용 없음."""

    @abstractmethod
    def find_for_update(self, funding_id: str) -> Funding | None:
        """펀딩 행을 잠그고 읽음(FOR UPDATE). 없으면 None. 부작용: 트랜잭션 끝까지 행 잠금."""

    @abstractmethod
    def find_by_invite_token(self, invite_token: str) -> Funding | None:
        """초대 토큰으로 펀딩을 잠금 없이 읽음. 없으면 None."""

    @abstractmethod
    def find_by_invite_token_for_update(self, invite_token: str) -> Funding | None:
        """초대 토큰으로 펀딩을 찾아 행을 잠그고 읽음. 없으면 None."""

    @abstractmethod
    def save(self, funding: Funding) -> None:
        """펀딩의 바뀔 수 있는 모든 열을 갱신함. 사전조건: 행이 있음. 예외: 유일 제약 위반 시 RepositoryConflict."""

    @abstractmethod
    def find_owner_stats(self, member_id: str) -> OwnerFundingStats:
        """회원의 진행 중 건수, 마지막 생일 펀딩 개설 시각, 작성 중 초안을 한 번에 읽음."""

    @abstractmethod
    def find_latest_by_member(self, member_id: str) -> Funding | None:
        """회원의 정리되지 않은 펀딩 중 가장 최근에 만든 1건을 읽음. 없으면 None."""

    @abstractmethod
    def find_history_by_member(self, member_id: str) -> list[Funding]:
        """회원의 펀딩 중 작성 중 · 정리됨을 뺀 것을 최근 만든 순으로 잠금 없이 읽음(내 펀딩 기록). 부작용 없음."""

    @abstractmethod
    def find_all_by_member_for_update(self, member_id: str) -> list[Funding]:
        """회원의 모든 펀딩 행을 잠그고 읽음(탈퇴 삭제용)."""

    @abstractmethod
    def delete_by_ids(self, funding_ids: list[str]) -> None:
        """펀딩 행을 삭제함. 신고 · 정정 이력 · 받을 곳은 연쇄 삭제됨. 없는 ID는 무시함."""

    @abstractmethod
    def find_open_expired_for_update(self, now: datetime, limit: int) -> list[Funding]:
        """마감 시각이 지난 진행 중 펀딩을 최대 limit건 잠그고 읽음. 다른 작업이 잠근 행은 건너뜀(SKIP LOCKED)."""

    @abstractmethod
    def find_purgeable_for_update(self, cutoff: datetime, limit: int) -> list[Funding]:
        """보관 기간 시작점(funding_rules.retention_started_at)이 cutoff 이하인 종료 · 멈춘 펀딩을 최대 limit건
        잠그고 읽음. 멈춤은 마감 · 멈춘 시각 중 늦은 때가 시작점임(D-14 G2). SKIP LOCKED."""

    @abstractmethod
    def find_stale_draft_ids(self, updated_before: datetime, limit: int) -> list[str]:
        """마지막 수정 시각이 updated_before 이하인 작성 중 펀딩 ID를 최대 limit건 잠그고 읽음(D-14 G1). SKIP LOCKED."""

    @abstractmethod
    def find_by_photo_keys(self, photo_keys: list[str]) -> list[Funding]:
        """사진 키를 참조하는 펀딩을 읽음(정리됨 포함)."""

    @abstractmethod
    def find_by_ids(self, funding_ids: list[str]) -> list[Funding]:
        """펀딩 ID 목록의 펀딩을 읽음. 없는 ID는 결과에 없음."""


class ReportRepositoryPort(Protocol):
    """신고 저장소 포트. 신고 · 정정 이력은 펀딩 행 잠금을 잡은 뒤에만 쓴다(잠금 순서: 펀딩 → 신고)."""

    @abstractmethod
    def insert(self, report: Report) -> None:
        """신고를 저장함. 예외: 신고 ID 중복이면 RepositoryConflict."""

    @abstractmethod
    def find(self, report_id: str) -> Report | None:
        """신고를 읽음. 없으면 None."""

    @abstractmethod
    def save(self, report: Report) -> None:
        """신고의 금액 · 상태 · 수정 횟수 · 정정 시각을 갱신함. 사전조건: 행이 있음."""

    @abstractmethod
    def list_by_funding(self, funding_id: str) -> list[Report]:
        """펀딩의 모든 신고를 신고 시각 순으로 읽음(UNCONFIRMED 포함)."""

    @abstractmethod
    def aggregate(self, funding_id: str) -> ReportTotals:
        """ACTIVE 신고를 종류별로 합산한 값을 반환함(합계 재계산 · 검증용)."""

    @abstractmethod
    def list_cheerer_nicknames(self, funding_id: str) -> list[str]:
        """ACTIVE 친구 신고의 별명을 신고 시각 순으로 반환함(주인공 화면 전용)."""

    @abstractmethod
    def count_unconfirmed(self, funding_id: str) -> int:
        """확인 안 됨 표시된 신고 수를 반환함."""

    @abstractmethod
    def anonymize_by_funding_ids(self, funding_ids: list[str]) -> None:
        """보관 기간 정리(D-14 G3): 펀딩들의 정정 이력을 지우고, 신고는 별명만 비우고 금액은 남기며
        신고 · 정정 시각을 그 달 1일(한국 시간)로 낮춤. 없으면 아무 일도 하지 않음."""

    @abstractmethod
    def add_correction(self, record: CorrectionRecord) -> None:
        """정정 이력 한 줄을 추가함(추가 전용)."""


class ReceiverRepositoryPort(Protocol):
    """받을 곳 저장소 포트. 평문은 다루지 않고 암호문과 가림값만 저장함."""

    @abstractmethod
    def find(self, funding_id: str) -> Receiver | None:
        """받을 곳을 읽음. 없으면 None."""

    @abstractmethod
    def upsert(self, receiver: Receiver) -> None:
        """받을 곳을 저장함(펀딩당 1건, 있으면 덮어씀). 사전조건: 펀딩 행이 있음."""

    @abstractmethod
    def hide(self, funding_id: str, delete_due_at: datetime) -> None:
        """받을 곳을 HIDDEN으로 바꾸고 삭제 기한을 정함. 받을 곳이 없으면 아무 일도 하지 않음."""

    @abstractmethod
    def show(self, funding_id: str) -> None:
        """받을 곳을 VISIBLE로 되돌리고 삭제 기한을 비움. 받을 곳이 없으면 아무 일도 하지 않음."""

    @abstractmethod
    def delete(self, funding_id: str) -> bool:
        """받을 곳 행을 삭제함. 삭제했으면 True, 원래 없었으면 False."""

    @abstractmethod
    def delete_due(self, now: datetime, limit: int) -> list[str]:
        """삭제 기한이 지난 받을 곳을 최대 limit건 삭제하고 펀딩 ID를 반환함. SKIP LOCKED."""


class ActivityLogPort(Protocol):
    """측정 · 운영 기록 포트(추가 전용). 개인정보를 담지 않음(NFR-21)."""

    @abstractmethod
    def record(self, entry: ActivityLogEntry) -> None:
        """기록 한 줄을 추가함. 같은 트랜잭션에서 커밋됨."""

    @abstractmethod
    def count_since(self, event_name: str, funding_id: str, since: datetime) -> int:
        """펀딩별로 since 이후 기록된 이벤트 횟수를 반환함(금액 확인 하루 횟수 판단)."""


class PolicyConfigPort(Protocol):
    """운영 설정값 포트. 설정 저장소에서 읽고 캐시함."""

    @abstractmethod
    def get_limits(self) -> PolicyLimits:
        """운영 설정값 13개를 반환함. 예외: 읽기 실패 + 이전 캐시 없음이면 StorageError."""


class KeyCipherPort(Protocol):
    """받을 곳 암호화 포트. 평문은 이 포트를 지난 뒤에만 저장소로 감."""

    @abstractmethod
    def encrypt(self, plain_text: str) -> str:
        """평문을 봉투 암호화해 저장용 문자열로 반환함. 예외: 키 서비스 오류 시 StorageError."""

    @abstractmethod
    def decrypt(self, cipher_text: str) -> str:
        """encrypt 결과를 복호화해 평문을 반환함. 예외: 키 서비스 오류 · 변조 시 StorageError."""


class EditTokenPort(Protocol):
    """신고 수정 토큰 포트. 토큰은 신고 ID에 묶인 서명값이며 서버에 저장하지 않음."""

    @abstractmethod
    def sign(self, report_id: str) -> str:
        """신고 ID의 수정 토큰을 만들어 반환함. 같은 ID는 항상 같은 토큰."""

    @abstractmethod
    def verify(self, report_id: str, token: str) -> bool:
        """토큰이 신고 ID의 것인지 상수 시간 비교로 확인함."""


class TokenGeneratorPort(Protocol):
    """초대 토큰 생성 포트."""

    @abstractmethod
    def new_invite_token(self) -> str:
        """무작위 128비트 이상, URL에 쓸 수 있는 문자열 토큰을 반환함."""


class ClockPort(Protocol):
    """시계 포트. 시간 의존 규칙을 시험에서 고정하기 위함."""

    @abstractmethod
    def now(self) -> datetime:
        """현재 시각(시간대 포함)을 반환함."""


class UnitOfWorkPort(Protocol):
    """트랜잭션 경계 포트."""

    @abstractmethod
    def transaction(self) -> AbstractContextManager[None]:
        """트랜잭션을 시작함. 블록이 끝나면 커밋, 예외가 나면 롤백함. 중첩하지 않음.

        예외: 커밋 실패 시 StorageError.
        """
