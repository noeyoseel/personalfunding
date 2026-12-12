"""정정 유스케이스(주인공): 신고 목록 · 금액 바로잡기 · 확인 안 됨 표시 · 입금 더하기 · 다 받았어요.

정정은 종료 뒤 정정 기간 안(+ "다 받았어요" 누르기 전)에만 가능하며, 합계는 정정과 같은 트랜잭션에서 다시 계산함.
"""

from dataclasses import replace
from datetime import datetime

from app.application.models import (
    CorrectionCreateRequest,
    CorrectionResponse,
    EventName,
    FundingReportListResponse,
    ManualDepositCreateRequest,
    ManualDepositResponse,
    ReceiptConfirmationResponse,
    ReportItem,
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
from app.application.support import log_entry, require_uuid, rules_summary, translate_violations
from app.domain import funding_rules, participation_rules
from app.domain.model import (
    CLOSED_STATUSES,
    CorrectionKind,
    CorrectionRecord,
    Funding,
    Report,
    ReportKind,
    ReportStatus,
    RuleViolation,
)


def _item(report: Report) -> ReportItem:
    """신고를 정정 화면 한 줄로 바꿈."""
    return ReportItem(
        report_id=report.report_id,
        nickname=report.nickname,
        amount=report.amount,
        original_amount=report.original_amount,
        kind=report.kind,
        status=report.status,
        reported_at=report.reported_at,
        corrected_at=report.corrected_at,
    )


class CorrectionService:
    """종료된 펀딩의 신고를 주인공이 바로잡고 마무리하는 흐름을 처리함."""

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

    @translate_violations
    def list_reports(self, member_id: str, funding_id: str) -> FundingReportListResponse:
        """정정 화면용 신고 목록을 돌려줌(UFR-CORR-010, 주인공 전용이라 개별 금액 포함).

        예외: FUNDING_NOT_FOUND(404), FUNDING_NOT_CLOSED(409).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find(funding_id), member_id)
            if funding.status not in CLOSED_STATUSES:
                raise RuleViolation("FUNDING_NOT_CLOSED")
            reports = self._reports.list_by_funding(funding_id)
            unconfirmed = self._reports.count_unconfirmed(funding_id)
        assert funding.target_amount is not None
        return FundingReportListResponse(
            items=[_item(report) for report in reports],
            total_reported=funding.total_reported,
            target_amount=funding.target_amount,
            progress_percent=funding_rules.progress_percent(funding.total_reported, funding.target_amount, False),
            unconfirmed_count=unconfirmed,
            correctable=funding_rules.is_correctable(funding, now, limits),
            correction_until=funding_rules.correction_until(funding, limits),
            rules=rules_summary(funding, funding_rules.decide_applied_rule(funding, now)),
        )

    @translate_violations
    def create_correction(
        self, member_id: str, funding_id: str, report_id: str, request: CorrectionCreateRequest
    ) -> CorrectionResponse:
        """신고 금액을 바로잡거나 "확인 안 됨"으로 표시하고, 실수로 표시했으면 되돌림(UFR-CORR-020 · 030).

        합계에서 빠지는 것은 확인 안 됨뿐이며, 되돌리면(RESTORE) 그 금액이 합계에 다시 들어감.

        예외: FUNDING_NOT_FOUND · REPORT_NOT_FOUND(404), FUNDING_NOT_CLOSED · CORRECTION_CLOSED(409),
        INVALID_AMOUNT · VALIDATION_FAILED(422, 확인 안 됨 신고의 금액 바로잡기 · 금액이 있는 되돌리기).
        부작용: 신고 갱신 + 합계 재계산 + 정정 이력 추가 + 측정 기록.
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        kind = CorrectionKind(request.type)
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            participation_rules.check_correctable(funding, now, limits)
            participation_rules.validate_correction(kind, request.amount, limits)
            report = self._reports.find(report_id) if funding_rules.is_valid_uuid(report_id) else None
            if report is None or report.funding_id != funding_id:
                raise RuleViolation("REPORT_NOT_FOUND")
            total = funding.total_reported
            if kind is CorrectionKind.AMOUNT_FIX:
                assert request.amount is not None
                if report.status is not ReportStatus.ACTIVE:
                    raise RuleViolation("VALIDATION_FAILED")
                total = participation_rules.recalculate_total(total, report.amount, request.amount)
                changed = replace(
                    report,
                    amount=request.amount,
                    original_amount=report.original_amount or report.amount,
                    corrected_at=now,
                )
                record = CorrectionRecord(report.report_id, kind, report.amount, request.amount, now)
            elif kind is CorrectionKind.RESTORE:
                if report.status is ReportStatus.ACTIVE:  # 이미 합계에 들어 있는 신고를 되돌림: 멱등
                    changed, record = report, None
                else:
                    total += report.amount
                    changed = replace(report, status=ReportStatus.ACTIVE, corrected_at=now)
                    record = CorrectionRecord(report.report_id, kind, None, report.amount, now)
            elif report.status is ReportStatus.UNCONFIRMED:  # 이미 표시된 신고를 다시 표시함: 멱등
                changed, record = report, None
            else:
                total -= report.amount
                changed = replace(report, status=ReportStatus.UNCONFIRMED, corrected_at=now)
                record = CorrectionRecord(report.report_id, kind, report.amount, None, now)
            if record is not None:
                self._reports.save(changed)
                self._reports.add_correction(record)
                funding = replace(funding, total_reported=total)
                self._fundings.save(funding)
                self._activity.record(
                    log_entry(now, EventName.CORRECTION_APPLIED, funding_id, step="correction", choice=request.type)
                )
        assert funding.target_amount is not None
        return CorrectionResponse(
            report=_item(changed),
            total_reported=funding.total_reported,
            progress_percent=funding_rules.progress_percent(funding.total_reported, funding.target_amount, False),
            rules=rules_summary(funding, funding_rules.decide_applied_rule(funding, now)),
        )

    @translate_violations
    def create_manual_deposit(
        self, member_id: str, funding_id: str, request: ManualDepositCreateRequest
    ) -> ManualDepositResponse:
        """신고 없이 들어온 입금을 더함(UFR-CORR-040). 친구 신고 수에는 세지 않음.

        예외: FUNDING_NOT_FOUND(404), FUNDING_NOT_CLOSED · CORRECTION_CLOSED(409),
        NICKNAME_REQUIRED · INVALID_AMOUNT(422).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            participation_rules.check_correctable(funding, now, limits)
            nickname = participation_rules.validate_nickname(request.nickname)
            participation_rules.validate_amount_range(request.amount, limits)
            report = Report(
                report_id=funding_rules.new_report_id(),
                funding_id=funding_id,
                nickname=nickname,
                amount=request.amount,
                original_amount=None,
                kind=ReportKind.MANUAL,
                status=ReportStatus.ACTIVE,
                reported_at=now,
                corrected_at=None,
                edit_count=0,
                first_amount=None,
            )
            self._reports.insert(report)
            self._reports.add_correction(
                CorrectionRecord(report.report_id, CorrectionKind.MANUAL_ADD, None, request.amount, now)
            )
            funding = replace(
                funding, total_reported=participation_rules.add_to_total(funding.total_reported, request.amount)
            )
            self._fundings.save(funding)
            self._activity.record(
                log_entry(now, EventName.MANUAL_DEPOSIT_ADDED, funding_id, step="correction", choice="MANUAL")
            )
        assert funding.target_amount is not None
        return ManualDepositResponse(
            report_id=report.report_id,
            kind=report.kind,
            total_reported=funding.total_reported,
            progress_percent=funding_rules.progress_percent(funding.total_reported, funding.target_amount, False),
            rules=rules_summary(funding, funding_rules.decide_applied_rule(funding, now)),
        )

    @translate_violations
    def confirm_receipt(self, member_id: str, funding_id: str) -> ReceiptConfirmationResponse:
        """ "다 받았어요"로 펀딩을 마무리함(UFR-CORR-050). 이미 눌렀으면 기존 결과를 그대로 돌려줌(멱등).

        예외: FUNDING_NOT_FOUND(404), FUNDING_NOT_CLOSED · CORRECTION_CLOSED(409).
        부작용: 받을 곳 즉시 삭제, 정정 끝, 측정 기록.
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            if funding.receipt_confirmed_at is not None:
                return self._receipt_response(funding, True, now)
            funding_rules.check_receipt_confirmable(funding, now, limits)
            self._receivers.delete(funding_id)
            funding = replace(funding, receipt_confirmed_at=now)
            self._fundings.save(funding)
            self._activity.record(log_entry(now, EventName.RECEIPT_CONFIRMED, funding_id, step="receipt"))
        return self._receipt_response(funding, True, now)

    def _receipt_response(self, funding: Funding, receiver_deleted: bool, now: datetime) -> ReceiptConfirmationResponse:
        """다 받았어요 응답을 만듦."""
        assert funding.receipt_confirmed_at is not None
        return ReceiptConfirmationResponse(
            receipt_confirmed_at=funding.receipt_confirmed_at,
            receiver_deleted=receiver_deleted,
            rules=rules_summary(funding, funding_rules.decide_applied_rule(funding, now)),
        )
