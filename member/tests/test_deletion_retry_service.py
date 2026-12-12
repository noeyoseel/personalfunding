"""DeletionRetryService(삭제 재요청 주기 작업) 테스트. 행위 계약 member/탈퇴삭제재요청.spec.ts 분기를 따름."""
from datetime import timedelta

from app.application.models import DeletionRetryOptions
from app.application.services import DeletionRetryService
from app.domain.member import PendingDeletion

from .fakes import NOW, FakeClock, FakeFundingClient, FakePendingDeletionRepository, FakeUnitOfWork

OPTIONS = DeletionRetryOptions(batch_size=100, alert_threshold=12)


def pending(member_id, minutes, attempts=0):
    return PendingDeletion(member_id, NOW + timedelta(minutes=minutes), attempts, None)


def build(pendings, funding=None):
    repo, uow, funding = FakePendingDeletionRepository(pendings), FakeUnitOfWork(), funding or FakeFundingClient()
    return DeletionRetryService(repo, funding, uow, FakeClock()), repo, funding, uow


def test_success_removes_record_and_counts_succeeded():
    service, repo, _, _ = build([pending("m1", 0)])
    result = service.retry_pending_deletions(OPTIONS)
    assert (result.succeeded, result.failed, result.remaining) == (1, 0, 0)
    assert repo.pendings == {}


def test_failure_records_attempt_and_counts_failed_and_remaining():
    service, repo, _, _ = build([pending("m1", 0), pending("m2", 1)], FakeFundingClient(fail_for=["m1"]))
    result = service.retry_pending_deletions(OPTIONS)
    assert (result.succeeded, result.failed, result.remaining) == (1, 1, 1)
    assert repo.pendings["m1"].attempt_count == 1 and repo.pendings["m1"].last_failed_at == NOW


def test_processes_oldest_first_up_to_batch_size():
    """최대 건수만 오래된 순으로 처리함."""
    items = [pending(f"m{i}", i) for i in range(5)]
    service, repo, funding, _ = build(items)
    result = service.retry_pending_deletions(DeletionRetryOptions(batch_size=3, alert_threshold=12))
    assert [c[1] for c in funding.calls] == ["m0", "m1", "m2"]
    assert (result.succeeded, result.remaining) == (3, 2)


def test_runs_inside_one_transaction_so_row_locks_last_until_end():
    service, _, _, uow = build([pending("m1", 0)])
    service.retry_pending_deletions(OPTIONS)
    assert uow.calls == ["begin", "commit"]


def test_unexpected_error_rolls_back():
    class Boom(FakeFundingClient):
        def delete_member_fundings(self, member_id):
            raise RuntimeError("예상 밖 오류")

    service, _, _, uow = build([pending("m1", 0)], Boom())
    try:
        service.retry_pending_deletions(OPTIONS)
    except RuntimeError:
        pass
    assert uow.calls == ["begin", "rollback"]


def test_delay_alert_logged_at_threshold_with_member_id_only(caplog):
    """시도 12회째 실패: '탈퇴 삭제 지연' 오류 로그(회원 ID만)를 남기고 계속 재시도 대상으로 둠."""
    service, repo, _, _ = build([pending("m1", 0, attempts=11)], FakeFundingClient(delete_error=True))
    with caplog.at_level("ERROR"):
        service.retry_pending_deletions(OPTIONS)
    assert "탈퇴 삭제 지연 member_id=m1" in caplog.text
    assert "m1" in repo.pendings


def test_no_alert_below_threshold(caplog):
    service, *_ = build([pending("m1", 0, attempts=5)], FakeFundingClient(delete_error=True))
    with caplog.at_level("ERROR"):
        service.retry_pending_deletions(OPTIONS)
    assert "탈퇴 삭제 지연" not in caplog.text
