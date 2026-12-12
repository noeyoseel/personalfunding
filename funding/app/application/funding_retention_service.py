"""보관 · 삭제 유스케이스: 오래된 작성 중 펀딩 삭제, 보관 기간이 지난 펀딩 정리, 탈퇴 회원의 펀딩 삭제."""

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
        """보관 기한이 지난 펀딩을 두 단계로 정리함(NFR-14 · 23, D-14). 단계마다 배치 크기만큼 트랜잭션을 나눔.

        1단계(G1): 마지막 수정 뒤 draft_retention_days가 지난 작성 중 펀딩을 통째로 삭제(받을 곳 · 신고 연쇄 삭제).
            사진은 펀딩이 사라져 참조 없음이 되므로 share 사진 정리가 지움.
        2단계(G2 · G3): 보관 기간 시작점(종료 시각, 멈춤은 마감 · 멈춘 시각 중 늦은 때) 뒤 report_retention_days가
            지난 펀딩의 정정 이력 · 받을 곳을 삭제하고, 신고는 별명만 비우며, 펀딩은 PURGED로 바꿔 통계 값만 남김.
        반환값: 정리 건수 · 작성 중 삭제 건수. 다시 불러도 이미 처리된 펀딩은 대상이 아니라 안전함(멱등).
        """
        limits = self._policy.get_limits()
        deleted_drafts = self._delete_stale_drafts(limits.draft_retention_days, limits.job_batch_size)
        purged = 0
        while True:
            with self._uow.transaction():
                now = self._clock.now()
                cutoff = now - timedelta(days=limits.report_retention_days)
                batch = self._fundings.find_purgeable_for_update(cutoff, limits.job_batch_size)
                self._reports.anonymize_by_funding_ids([funding.funding_id for funding in batch])
                for funding in batch:
                    self._receivers.delete(funding.funding_id)
                    self._fundings.save(funding_rules.purge_funding(funding))
                    self._activity.record(log_entry(now, EventName.FUNDING_PURGED, funding.funding_id, step="purge"))
            purged += len(batch)
            if len(batch) < limits.job_batch_size:
                return PurgeExpiredJobResponse(purged_count=purged, deleted_draft_count=deleted_drafts)

    def _delete_stale_drafts(self, retention_days: int, batch_size: int) -> int:
        """오래 고치지 않은 작성 중 펀딩을 배치 단위로 삭제하고 건수를 반환함.

        부작용: 측정 기록(DRAFTS_EXPIRED_DELETED)에는 펀딩 ID 없이 배치별 건수만 남김.
        """
        deleted = 0
        while True:
            with self._uow.transaction():
                now = self._clock.now()
                ids = self._fundings.find_stale_draft_ids(now - timedelta(days=retention_days), batch_size)
                if ids:
                    self._fundings.delete_by_ids(ids)
                    self._activity.record(
                        log_entry(now, EventName.DRAFTS_EXPIRED_DELETED, step="purge", choice=str(len(ids)))
                    )
            deleted += len(ids)
            if len(ids) < batch_size:
                return deleted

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
