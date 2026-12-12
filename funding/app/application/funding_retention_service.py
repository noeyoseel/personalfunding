"""보관 · 삭제 유스케이스: 보관 기간이 지난 펀딩 정리, 탈퇴 회원의 펀딩 삭제."""

from datetime import timedelta

from app.application.models import (
    EventName,
    MemberDeletionRequest,
    MemberDeletionResponse,
    PurgeExpiredJobResponse,
)
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    ReportRepositoryPort,
    UnitOfWorkPort,
)
from app.application.support import log_entry
from app.domain import funding_rules


class FundingRetentionService:
    """개인 식별 값을 오래 쥐지 않기 위한 정리 처리."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        reports: ReportRepositoryPort,
        receivers: ReceiverRepositoryPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        clock: ClockPort,
    ):
        self._uow = uow
        self._fundings = fundings
        self._reports = reports
        self._receivers = receivers
        self._activity = activity
        self._policy = policy
        self._clock = clock

    def purge_expired(self) -> PurgeExpiredJobResponse:
        """종료 뒤 보관 기간(report_retention_days)이 지난 펀딩을 정리함(NFR-14).

        방법: 신고 · 정정 이력 · 받을 곳을 삭제하고 펀딩은 개인 식별 값을 비운 PURGED 상태로 남김.
        반환값: 정리한 건수. 같은 작업을 다시 불러도 이미 정리된 펀딩은 대상이 아니라 안전함.
        """
        limits = self._policy.get_limits()
        purged = 0
        while True:
            with self._uow.transaction():
                now = self._clock.now()
                cutoff = now - timedelta(days=limits.report_retention_days)
                batch = self._fundings.find_purgeable_for_update(cutoff, limits.job_batch_size)
                for funding in batch:
                    self._reports.delete_by_funding(funding.funding_id)
                    self._receivers.delete(funding.funding_id)
                    self._fundings.save(funding_rules.purge_funding(funding))
                    self._activity.record(log_entry(now, EventName.FUNDING_PURGED, funding.funding_id, step="purge"))
            purged += len(batch)
            if len(batch) < limits.job_batch_size:
                return PurgeExpiredJobResponse(purged_count=purged)

    def delete_member_fundings(self, request: MemberDeletionRequest) -> MemberDeletionResponse:
        """탈퇴한 회원의 펀딩을 신고 · 정정 이력 · 받을 곳과 함께 삭제함(S1-b). 없으면 빈 결과(멱등).

        부작용: 측정 기록(MEMBER_FUNDINGS_DELETED)에는 회원 ID 없이 건수만 남김.
        """
        with self._uow.transaction():
            now = self._clock.now()
            fundings = self._fundings.find_all_by_member_for_update(request.member_id)
            ids = [funding.funding_id for funding in fundings]
            if ids:
                self._fundings.delete_by_ids(ids)
                self._activity.record(
                    log_entry(now, EventName.MEMBER_FUNDINGS_DELETED, step="withdraw", choice=str(len(ids)))
                )
        return MemberDeletionResponse(deleted_funding_ids=ids, deleted_count=len(ids))
