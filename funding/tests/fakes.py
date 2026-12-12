"""시험용 가짜 포트 구현(메모리). 포트 상속 없이 같은 메서드만 갖는 오리 타이핑이며 실제 서비스 · 라우터와 함께 씀."""

import copy
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.application.correction_service import CorrectionService
from app.application.funding_job_service import FundingJobService
from app.application.funding_query_service import FundingQueryService
from app.application.funding_retention_service import FundingRetentionService
from app.application.funding_service import FundingService
from app.application.funding_services import FundingServices
from app.application.invitation_service import InvitationService
from app.application.models import ActivityLogEntry, ApiConfig
from app.application.participation_service import ParticipationService
from app.application.ports import RepositoryConflict, StorageError
from app.application.receiver_service import ReceiverService
from app.domain import funding_rules
from app.domain.model import (
    ACTIVE_STATUSES,
    CorrectionRecord,
    Funding,
    FundingGrade,
    FundingRules,
    FundingStatus,
    Gift,
    LinkSettings,
    OwnerFundingStats,
    PolicyLimits,
    Receiver,
    ReceiverType,
    ReceiverVisibility,
    Report,
    ReportKind,
    ReportStatus,
    ReportTotals,
    ShortfallRule,
    SurplusRule,
)
from app.infrastructure.hmac_edit_token_signer import HmacEditTokenSigner
from app.presentation.api import create_app
from app.presentation.security import InternalTokenGuard

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=UTC)  # 시험 기준 시각(한국 시간 12시)
INTERNAL_TOKEN = "unit-test-internal-token"  # 시험 전용 값(실제 비밀 아님)
EDIT_SECRET = b"unit-test-edit-secret"  # 시험 전용 값(실제 비밀 아님)
OWNER = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
LIMITS = PolicyLimits(
    target_min_amount=50_000,
    target_max_amount=1_000_000,
    active_funding_limit=1,
    birthday_interval_days=365,
    birthday_max_days=30,
    participant_limit=50,
    correction_days=7,
    receiver_delete_days=7,
    report_retention_days=365,
    draft_retention_days=30,
    job_batch_size=500,
    confirm_floor_amount=100_000,
    amount_check_daily_limit=150,
    report_edit_limit=3,
)


class Store:
    """가짜 저장소들이 함께 쓰는 메모리 상태. 트랜잭션 롤백을 위해 통째로 복사됨."""

    def __init__(self) -> None:
        self.fundings: dict[str, Funding] = {}
        self.reports: dict[str, Report] = {}
        self.corrections: list[CorrectionRecord] = []
        self.receivers: dict[str, Receiver] = {}
        self.logs: list[ActivityLogEntry] = []

    def snapshot(self) -> dict[str, Any]:
        """롤백용 복사본을 만듦."""
        return copy.deepcopy(self.__dict__)

    def restore(self, state: dict[str, Any]) -> None:
        """복사본 상태로 되돌림."""
        self.__dict__.update(copy.deepcopy(state))


class FakeClock:
    """고정 시계. advance로 시간을 앞으로 보냄."""

    def __init__(self, now: datetime = NOW) -> None:
        self.current = now

    def now(self) -> datetime:
        """고정된 현재 시각."""
        return self.current

    def advance(self, **delta: float) -> None:
        """시각을 앞으로 보냄."""
        self.current += timedelta(**delta)


class FakeUow:
    """메모리 트랜잭션: 예외가 나면 시작 때 복사본으로 되돌림. fail_commit이면 커밋 단계에서 저장 실패를 냄."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.fail_commit = False
        self.depth = 0

    @contextmanager
    def transaction(self):  # type: ignore[no-untyped-def]
        """블록 단위 트랜잭션."""
        assert self.depth == 0, "트랜잭션 중첩"
        state = self.store.snapshot()
        self.depth += 1
        try:
            yield
            if self.fail_commit:
                raise StorageError("commit failed")
        except BaseException:
            self.store.restore(state)
            raise
        finally:
            self.depth -= 1


class FakeFundingRepo:
    """펀딩 가짜 저장소. 유일 제약(회원별 진행 중 1건 · 작성 중 1건 · 초대 토큰)을 흉내 냄."""

    def __init__(self, store: Store) -> None:
        self.s = store

    def _check_unique(self, f: Funding) -> None:
        for other in self.s.fundings.values():
            if other.funding_id == f.funding_id:
                continue
            if f.invite_token and other.invite_token == f.invite_token:
                raise RepositoryConflict("uq_funding_invite_token")
            if f.owner_member_id and other.owner_member_id == f.owner_member_id:
                if f.status in ACTIVE_STATUSES and other.status in ACTIVE_STATUSES:
                    raise RepositoryConflict("uq_funding_member_active")
                if f.status is FundingStatus.DRAFT and other.status is FundingStatus.DRAFT:
                    raise RepositoryConflict("uq_funding_member_draft")

    def insert(self, funding: Funding) -> None:
        self._check_unique(funding)
        self.s.fundings[funding.funding_id] = funding

    def find(self, funding_id: str) -> Funding | None:
        return self.s.fundings.get(funding_id)

    find_for_update = find

    def find_by_invite_token(self, invite_token: str) -> Funding | None:
        return next((f for f in self.s.fundings.values() if f.invite_token == invite_token), None)

    find_by_invite_token_for_update = find_by_invite_token

    def save(self, funding: Funding) -> None:
        self._check_unique(funding)
        self.s.fundings[funding.funding_id] = funding

    def find_owner_stats(self, member_id: str) -> OwnerFundingStats:
        mine = [f for f in self.s.fundings.values() if f.owner_member_id == member_id]
        opened = [f.opened_at for f in mine if f.opened_at]
        return OwnerFundingStats(
            sum(1 for f in mine if f.status in ACTIVE_STATUSES),
            max(opened) if opened else None,
            next((f for f in mine if f.status is FundingStatus.DRAFT), None),
        )

    def find_latest_by_member(self, member_id: str) -> Funding | None:
        mine = [
            f
            for f in self.s.fundings.values()
            if f.owner_member_id == member_id and f.status is not FundingStatus.PURGED
        ]
        return max(mine, key=lambda f: f.created_at) if mine else None

    def find_history_by_member(self, member_id: str) -> list[Funding]:
        hidden = (FundingStatus.DRAFT, FundingStatus.PURGED)
        mine = [f for f in self.s.fundings.values() if f.owner_member_id == member_id and f.status not in hidden]
        return sorted(mine, key=lambda f: f.created_at, reverse=True)

    def find_all_by_member_for_update(self, member_id: str) -> list[Funding]:
        return [f for f in self.s.fundings.values() if f.owner_member_id == member_id]

    def delete_by_ids(self, funding_ids: list[str]) -> None:
        for fid in funding_ids:
            self.s.fundings.pop(fid, None)
            self.s.receivers.pop(fid, None)
            for rid in [r.report_id for r in self.s.reports.values() if r.funding_id == fid]:
                del self.s.reports[rid]

    def find_open_expired_for_update(self, now: datetime, limit: int) -> list[Funding]:
        rows = [
            f
            for f in self.s.fundings.values()
            if f.status is FundingStatus.OPEN and f.deadline_at and f.deadline_at <= now
        ]
        return rows[:limit]

    def find_purgeable_for_update(self, cutoff: datetime, limit: int) -> list[Funding]:
        started = [(funding_rules.retention_started_at(f), f) for f in self.s.fundings.values()]
        rows = sorted(((at, f) for at, f in started if at is not None and at <= cutoff), key=lambda pair: pair[0])
        return [f for _, f in rows][:limit]

    def find_stale_draft_ids(self, updated_before: datetime, limit: int) -> list[str]:
        rows = [
            f for f in self.s.fundings.values() if f.status is FundingStatus.DRAFT and f.updated_at <= updated_before
        ]
        return [f.funding_id for f in sorted(rows, key=lambda f: f.updated_at)][:limit]

    def find_by_photo_keys(self, photo_keys: list[str]) -> list[Funding]:
        return [f for f in self.s.fundings.values() if f.gift and f.gift.photo_key in photo_keys]

    def find_by_ids(self, funding_ids: list[str]) -> list[Funding]:
        return [f for f in self.s.fundings.values() if f.funding_id in funding_ids]


class FakeReportRepo:
    """신고 가짜 저장소."""

    def __init__(self, store: Store) -> None:
        self.s = store

    def insert(self, report: Report) -> None:
        if report.report_id in self.s.reports:
            raise RepositoryConflict("pk_report")
        self.s.reports[report.report_id] = report

    def find(self, report_id: str) -> Report | None:
        return self.s.reports.get(report_id)

    def save(self, report: Report) -> None:
        self.s.reports[report.report_id] = report

    def list_by_funding(self, funding_id: str) -> list[Report]:
        return sorted((r for r in self.s.reports.values() if r.funding_id == funding_id), key=lambda r: r.reported_at)

    def aggregate(self, funding_id: str) -> ReportTotals:
        rows = [r for r in self.list_by_funding(funding_id) if r.status is ReportStatus.ACTIVE]

        def total(kind: ReportKind) -> int:
            return sum(r.amount for r in rows if r.kind is kind)

        return ReportTotals(
            total(ReportKind.FRIEND),
            total(ReportKind.OWNER_SHARE),
            total(ReportKind.MANUAL),
            sum(1 for r in rows if r.kind is ReportKind.FRIEND),
        )

    def list_cheerer_nicknames(self, funding_id: str) -> list[str]:
        return [
            r.nickname
            for r in self.list_by_funding(funding_id)
            if r.kind is ReportKind.FRIEND and r.status is ReportStatus.ACTIVE
        ]

    def count_unconfirmed(self, funding_id: str) -> int:
        return sum(1 for r in self.list_by_funding(funding_id) if r.status is ReportStatus.UNCONFIRMED)

    def anonymize_by_funding_ids(self, funding_ids: list[str]) -> None:
        targets = [r for r in self.s.reports.values() if r.funding_id in funding_ids]
        ids = {r.report_id for r in targets}
        self.s.corrections = [c for c in self.s.corrections if c.report_id not in ids]
        for r in targets:
            corrected = funding_rules.month_floor(r.corrected_at) if r.corrected_at else None
            self.s.reports[r.report_id] = replace(
                r, nickname=None, reported_at=funding_rules.month_floor(r.reported_at), corrected_at=corrected
            )

    def add_correction(self, record: CorrectionRecord) -> None:
        self.s.corrections.append(record)


class FakeReceiverRepo:
    """받을 곳 가짜 저장소."""

    def __init__(self, store: Store) -> None:
        self.s = store

    def find(self, funding_id: str) -> Receiver | None:
        return self.s.receivers.get(funding_id)

    def upsert(self, receiver: Receiver) -> None:
        self.s.receivers[receiver.funding_id] = receiver

    def hide(self, funding_id: str, delete_due_at: datetime) -> None:
        if funding_id in self.s.receivers:
            self.s.receivers[funding_id] = replace(
                self.s.receivers[funding_id], visibility=ReceiverVisibility.HIDDEN, delete_due_at=delete_due_at
            )

    def show(self, funding_id: str) -> None:
        if funding_id in self.s.receivers:
            self.s.receivers[funding_id] = replace(
                self.s.receivers[funding_id], visibility=ReceiverVisibility.VISIBLE, delete_due_at=None
            )

    def delete(self, funding_id: str) -> bool:
        return self.s.receivers.pop(funding_id, None) is not None

    def delete_due(self, now: datetime, limit: int) -> list[str]:
        due = [r.funding_id for r in self.s.receivers.values() if r.delete_due_at and r.delete_due_at <= now][:limit]
        for fid in due:
            del self.s.receivers[fid]
        return due


class FakeActivityLog:
    """측정 기록 가짜 저장소."""

    def __init__(self, store: Store) -> None:
        self.s = store

    def record(self, entry: ActivityLogEntry) -> None:
        self.s.logs.append(entry)

    def count_since(self, event_name: str, funding_id: str, since: datetime) -> int:
        return sum(
            1
            for e in self.s.logs
            if e.event_name == event_name and e.funding_id == funding_id and e.occurred_at >= since
        )


class FakePolicy:
    """고정 정책값. 바꿔 끼우려면 limits 속성을 교체함."""

    def __init__(self, limits: PolicyLimits = LIMITS) -> None:
        self.limits = limits
        self.fail = False

    def get_limits(self) -> PolicyLimits:
        if self.fail:
            raise StorageError("policy unavailable")
        return self.limits


class FakeCipher:
    """가역 가짜 암호화(실제 암호 아님). 암호문에 평문이 그대로 보이지 않게 뒤집어 base64로 감쌈."""

    def __init__(self) -> None:
        self.fail = False

    def encrypt(self, plain_text: str) -> str:
        import base64

        if self.fail:
            raise StorageError("kms down")
        return "fake1." + base64.urlsafe_b64encode(plain_text[::-1].encode()).decode()

    def decrypt(self, cipher_text: str) -> str:
        import base64

        if self.fail:
            raise StorageError("kms down")
        return base64.urlsafe_b64decode(cipher_text.removeprefix("fake1.").encode()).decode()[::-1]


class FakeTokens:
    """순서대로 만드는 초대 토큰(시험 전용)."""

    def __init__(self) -> None:
        self.count = 0

    def new_invite_token(self) -> str:
        self.count += 1
        return f"invite-token-{self.count:04d}-abcdefghijklmnopqrstuv"


class World:
    """시험 한 건의 전체 환경: 저장소 · 가짜 포트 · 서비스 · 앱 · 클라이언트."""

    def __init__(self) -> None:
        from fastapi.testclient import TestClient

        self._seq = 0
        self.store = Store()
        self.clock = FakeClock()
        self.uow = FakeUow(self.store)
        self.fundings = FakeFundingRepo(self.store)
        self.reports = FakeReportRepo(self.store)
        self.receivers = FakeReceiverRepo(self.store)
        self.activity = FakeActivityLog(self.store)
        self.policy = FakePolicy()
        self.cipher = FakeCipher()
        self.tokens = FakeTokens()
        self.edit_tokens = HmacEditTokenSigner(EDIT_SECRET)
        self.links = LinkSettings("http://localhost:3000/i/", "http://localhost:4566/photo/")
        u, f, r, rc, a, p, c = (
            self.uow,
            self.fundings,
            self.reports,
            self.receivers,
            self.activity,
            self.policy,
            self.clock,
        )
        self.services = FundingServices(
            funding=FundingService(u, f, rc, a, p, self.tokens, c, self.links),
            query=FundingQueryService(u, f, r, rc, p, c, self.links),
            invitation=InvitationService(u, f, a, p, c, self.links),
            participation=ParticipationService(u, f, r, rc, a, p, self.edit_tokens, c),
            correction=CorrectionService(u, f, r, rc, a, p, c),
            receiver=ReceiverService(u, f, rc, self.cipher, a, p, c),
            job=FundingJobService(u, f, rc, a, p, c),
            retention=FundingRetentionService(u, f, r, rc, a, p, c),
        )
        self.app = create_app(self.services, InternalTokenGuard(INTERNAL_TOKEN), ApiConfig())
        self.client = TestClient(self.app, raise_server_exceptions=False)

    # ----- 요청 도우미 -----
    def owner(self, member: str = OWNER) -> dict[str, str]:
        """주인공 요청 헤더."""
        return {"X-Member-Id": member}

    def internal(self, **extra: str) -> dict[str, str]:
        """내부 호출 헤더."""
        return {"X-Internal-Token": INTERNAL_TOKEN, **extra}

    # ----- 자료 심기 -----
    def seed_funding(self, **override: Any) -> Funding:
        """기본값(진행 중, 목표 10만 원 · 5명, 마감 내일)에 override를 얹은 펀딩을 저장소에 직접 넣음."""
        self._seq += 1
        n = self._seq
        base = Funding(
            funding_id=f"aaaaaaaa-0000-4000-8000-{n:012d}",
            owner_member_id=OWNER,
            occasion="BIRTHDAY",
            owner_nickname="하나",
            status=FundingStatus.OPEN,
            gift=Gift("에어팟", 100_000, "https://shop.example.com/p/1", "k7Qm2xLp9RtV4bNc8sWe1a"),
            target_amount=100_000,
            expected_friend_count=5,
            usual_gift_amount=None,
            rules=FundingRules(ShortfallRule.OWNER_COVERS, SurplusRule.SPEND_ON_GIFT),
            birthday=date(2026, 12, 20),
            deadline_at=NOW + timedelta(days=1),
            invite_token=f"seed-token-{n:04d}-abcdefghijklmnopqrstuv",
            grade=FundingGrade.NORMAL,
            total_reported=0,
            friend_report_count=0,
            created_at=NOW - timedelta(days=2),
            updated_at=NOW - timedelta(days=2),
            opened_at=NOW - timedelta(days=1),
            closed_at=None,
            receipt_confirmed_at=None,
            paused_at=None,
            status_reason=None,
        )
        funding = replace(base, **override)
        self.store.fundings[funding.funding_id] = funding
        return funding

    def seed_draft(self, **override: Any) -> Funding:
        """작성 중 빈 초안을 넣음."""
        blank: dict[str, Any] = dict(
            status=FundingStatus.DRAFT,
            gift=None,
            target_amount=None,
            expected_friend_count=None,
            rules=None,
            birthday=None,
            deadline_at=None,
            invite_token=None,
            grade=None,
            opened_at=None,
        )
        return self.seed_funding(**{**blank, **override})

    def seed_receiver(
        self, funding_id: str, visibility: ReceiverVisibility = ReceiverVisibility.VISIBLE, due: datetime | None = None
    ) -> None:
        """링크형 받을 곳을 넣음(암호문은 가짜 암호화 결과)."""
        import json

        plain = json.dumps(
            {
                "type": "TRANSFER_LINK",
                "transferLink": "https://qr.kakaopay.com/Ej7wishmoa",
                "bankCode": None,
                "accountNumber": None,
                "holderName": None,
            }
        )
        self.store.receivers[funding_id] = Receiver(
            funding_id, ReceiverType.TRANSFER_LINK, self.cipher.encrypt(plain), "연결됨", visibility, due
        )

    def seed_report(self, funding_id: str, amount: int = 10_000, nickname: str = "친구", **override: Any) -> Report:
        """친구 신고를 넣고 펀딩 합계 · 참여 수에도 반영함."""
        n = len(self.store.reports) + 1
        base = Report(
            f"bbbbbbbb-0000-4000-8000-{n:012d}",
            funding_id,
            nickname,
            amount,
            None,
            ReportKind.FRIEND,
            ReportStatus.ACTIVE,
            NOW,
            None,
            0,
            amount,
        )
        report = replace(base, **override)
        self.store.reports[report.report_id] = report
        if report.status is ReportStatus.ACTIVE:
            f = self.store.fundings[funding_id]
            self.store.fundings[funding_id] = replace(
                f,
                total_reported=f.total_reported + report.amount,
                friend_report_count=f.friend_report_count + (1 if report.kind is ReportKind.FRIEND else 0),
            )
        return report

    def edit_header(self, report_id: str) -> dict[str, str]:
        """신고 수정 토큰 헤더."""
        return {"X-Edit-Token": self.edit_tokens.sign(report_id)}
