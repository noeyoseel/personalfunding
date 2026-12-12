"""주기 작업 유스케이스: 마감 일괄 종료, 받을 곳 기한 삭제. 같은 작업을 여러 번 불러도 안전함(멱등)."""

from dataclasses import replace

from app.application.models import CloseExpiredJobResponse, EventName, PurgeReceiversJobResponse
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    UnitOfWorkPort,
)
from app.application.support import log_entry
from app.domain import participation_rules, receiver_rules
from app.domain.model import FundingStatus


class FundingJobService:
    """내부 주기 호출로 돌아가는 일괄 처리. 한 번에 처리할 건수는 설정(job_batch_size)이 정함."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        receivers: ReceiverRepositoryPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        clock: ClockPort,
    ):
        self._uow = uow
        self._fundings = fundings
        self._receivers = receivers
        self._activity = activity
        self._policy = policy
        self._clock = clock

    def close_expired(self) -> CloseExpiredJobResponse:
        """마감 시각이 지난 진행 중 펀딩을 CLOSED_DEADLINE으로 닫음(UFR-FUND-100).

        방법: 배치 건수만큼 잠그고(SKIP LOCKED) 처리하는 트랜잭션을 남은 건이 배치보다 적을 때까지 반복함.
        부작용: 상태 · 종료 시각 저장, 받을 곳 가림 + 삭제 기한, 종료 측정 기록. 반환값: 닫은 건수.
        """
        limits = self._policy.get_limits()
        closed = 0
        while True:
            with self._uow.transaction():
                now = self._clock.now()
                batch = self._fundings.find_open_expired_for_update(now, limits.job_batch_size)
                for funding in batch:
                    self._fundings.save(replace(funding, status=FundingStatus.CLOSED_DEADLINE, closed_at=now))
                    self._receivers.hide(funding.funding_id, receiver_rules.delete_due_at(now, limits))
                    self._activity.record(
                        log_entry(
                            now,
                            EventName.FUNDING_CLOSED,
                            funding.funding_id,
                            step="close",
                            choice="DEADLINE",
                            amount=participation_rules.goal_ratio(funding.total_reported, funding),
                        )
                    )
            closed += len(batch)
            if len(batch) < limits.job_batch_size:
                return CloseExpiredJobResponse(closed_count=closed)

    def purge_receivers(self) -> PurgeReceiversJobResponse:
        """삭제 기한이 지난 받을 곳을 삭제함(UFR-RECV-030). 반환값: 삭제한 건수."""
        limits = self._policy.get_limits()
        deleted = 0
        while True:
            with self._uow.transaction():
                now = self._clock.now()
                funding_ids = self._receivers.delete_due(now, limits.job_batch_size)
                for funding_id in funding_ids:
                    self._activity.record(log_entry(now, EventName.RECEIVER_PURGED, funding_id, step="purge"))
            deleted += len(funding_ids)
            if len(funding_ids) < limits.job_batch_size:
                return PurgeReceiversJobResponse(deleted_count=deleted)
