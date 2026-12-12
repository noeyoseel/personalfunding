"""친구 참여 유스케이스: 보냈어요 신고 만들기 · 내 신고 보기 · 내 신고 고치기.

신고와 합계 갱신은 같은 트랜잭션에서 펀딩 행 잠금 아래 처리함. 목표에 닿으면 같은 트랜잭션에서 펀딩을 종료함.
"""

from dataclasses import replace
from datetime import datetime

from app.application.models import (
    EventName,
    FundingError,
    MyReportResponse,
    ReportCreateRequest,
    ReportCreateResponse,
    ReportUpdateRequest,
    ReportUpdateResponse,
)
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    EditTokenPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    ReportRepositoryPort,
    RepositoryConflict,
    UnitOfWorkPort,
)
from app.application.support import log_entry, translate_violations
from app.domain import funding_rules, participation_rules, receiver_rules
from app.domain.model import (
    CLOSED_STATUSES,
    CorrectionKind,
    CorrectionRecord,
    Funding,
    FundingStatus,
    PolicyLimits,
    Report,
    ReportKind,
    ReportStatus,
    RuleViolation,
)


class ParticipationService:
    """친구의 신고를 받아 합계에 더하고 목표 도달 시 펀딩을 종료함."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        reports: ReportRepositoryPort,
        receivers: ReceiverRepositoryPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        edit_tokens: EditTokenPort,
        clock: ClockPort,
    ):
        self._uow = uow
        self._fundings = fundings
        self._reports = reports
        self._receivers = receivers
        self._activity = activity
        self._policy = policy
        self._edit_tokens = edit_tokens
        self._clock = clock

    @translate_violations
    def create_report(self, invite_token: str, request: ReportCreateRequest) -> tuple[ReportCreateResponse, bool]:
        """ "보냈어요" 신고를 저장함(UFR-PART-050).

        반환값: (응답, 새로 만들었는지). 같은 신고 ID를 다시 보내면 기존 결과와 같은 수정 토큰을 돌려줌(200).
        예외: FUNDING_UNAVAILABLE(404), FUNDING_CLOSED · PARTICIPANT_LIMIT(409),
        NICKNAME_REQUIRED · INVALID_AMOUNT(422), 저장 실패는 StorageError(503).
        부작용: 신고 저장 + 합계 · 참여 수 갱신 + 목표 도달 시 CLOSED_GOAL · 받을 곳 가림 · 측정 기록.
        """
        limits = self._policy.get_limits()
        try:
            with self._uow.transaction():
                now = self._clock.now()
                funding = participation_rules.ensure_visible_to_friend(
                    self._fundings.find_by_invite_token_for_update(invite_token)
                )
                existing = self._reports.find(request.report_id)
                if existing is not None:
                    return self._existing_response(funding, existing), False
                participation_rules.check_reportable(funding, now)
                nickname = participation_rules.validate_report(request.nickname, request.amount, funding, limits)
                self._reports.insert(
                    Report(
                        report_id=request.report_id,
                        funding_id=funding.funding_id,
                        nickname=nickname,
                        amount=request.amount,
                        original_amount=None,
                        kind=ReportKind.FRIEND,
                        status=ReportStatus.ACTIVE,
                        reported_at=now,
                        corrected_at=None,
                        edit_count=0,
                        first_amount=request.amount,
                    )
                )
                updated = replace(
                    funding,
                    total_reported=participation_rules.add_to_total(funding.total_reported, request.amount),
                    friend_report_count=funding.friend_report_count + 1,
                )
                updated = self._close_if_goal(updated, now, limits)
                self._fundings.save(updated)
                self._activity.record(
                    log_entry(
                        now,
                        EventName.REPORT_CREATED,
                        funding.funding_id,
                        step="report",
                        amount=participation_rules.amount_ratio(request.amount, funding),
                    )
                )
        except RepositoryConflict as conflict:  # 같은 신고 ID가 다른 펀딩에 이미 있음
            raise FundingError("VALIDATION_FAILED") from conflict
        return (
            ReportCreateResponse(
                report_id=request.report_id,
                edit_token=self._edit_tokens.sign(request.report_id),
                cheer_count=updated.friend_report_count,
                closed=updated.status in CLOSED_STATUSES,
            ),
            True,
        )

    def _existing_response(self, funding: Funding, existing: Report) -> ReportCreateResponse:
        """같은 신고 ID 재시도에 기존 결과를 돌려줌. 다른 펀딩의 신고 ID면 입력 오류로 봄."""
        if existing.funding_id != funding.funding_id or existing.kind is not ReportKind.FRIEND:
            raise RuleViolation("VALIDATION_FAILED")
        return ReportCreateResponse(
            report_id=existing.report_id,
            edit_token=self._edit_tokens.sign(existing.report_id),
            cheer_count=funding.friend_report_count,
            closed=funding.status in CLOSED_STATUSES,
        )

    def _close_if_goal(self, funding: Funding, now: datetime, limits: PolicyLimits) -> Funding:
        """합계가 목표 이상이면 펀딩을 CLOSED_GOAL로 닫고 받을 곳을 가림. 아니면 그대로 반환함."""
        if funding.target_amount is None or not participation_rules.is_goal_reached(
            funding.total_reported, funding.target_amount
        ):
            return funding
        self._receivers.hide(funding.funding_id, receiver_rules.delete_due_at(now, limits))
        self._activity.record(
            log_entry(
                now,
                EventName.FUNDING_CLOSED,
                funding.funding_id,
                step="close",
                choice="GOAL",
                amount=participation_rules.goal_ratio(funding.total_reported, funding),
            )
        )
        return replace(funding, status=FundingStatus.CLOSED_GOAL, closed_at=now)

    def _load_my_report(self, funding: Funding, report_id: str) -> Report:
        """신고를 읽고 이 펀딩의 친구 신고인지 확인함. 아니면 REPORT_NOT_FOUND."""
        report = self._reports.find(report_id) if funding_rules.is_valid_uuid(report_id) else None
        if report is None or report.funding_id != funding.funding_id or report.kind is not ReportKind.FRIEND:
            raise RuleViolation("REPORT_NOT_FOUND")
        return report

    def _verify_edit_token(self, report_id: str, edit_token: str) -> None:
        """수정 토큰을 확인함. 신고 존재 여부를 알리지 않으려고 신고를 읽기 전에 먼저 검사함."""
        if not self._edit_tokens.verify(report_id, edit_token):
            raise FundingError("EDIT_TOKEN_MISMATCH")

    @translate_violations
    def get_my_report(self, invite_token: str, report_id: str, edit_token: str) -> MyReportResponse:
        """내 신고를 돌려줌(UFR-PART-060). 수정 토큰이 신고 ID와 맞아야 함.

        예외: EDIT_TOKEN_MISMATCH(403), FUNDING_UNAVAILABLE · REPORT_NOT_FOUND(404).
        """
        self._verify_edit_token(report_id, edit_token)
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = participation_rules.ensure_visible_to_friend(self._fundings.find_by_invite_token(invite_token))
            report = self._load_my_report(funding, report_id)
        editable = (
            participation_rules.is_editable(funding, now)
            and report.status is ReportStatus.ACTIVE
            and report.edit_count < limits.report_edit_limit
        )
        return MyReportResponse(
            report_id=report.report_id, nickname=report.nickname, amount=report.amount, editable=editable
        )

    @translate_violations
    def update_my_report(
        self, invite_token: str, report_id: str, edit_token: str, request: ReportUpdateRequest
    ) -> ReportUpdateResponse:
        """내 신고의 별명 · 금액을 고침(UFR-PART-070). 진행 중일 때만, 신고당 상한(설정) 횟수까지 가능함.

        예외: EDIT_TOKEN_MISMATCH(403), FUNDING_UNAVAILABLE · REPORT_NOT_FOUND(404), FUNDING_CLOSED ·
        EDIT_LIMIT_REACHED(409), NICKNAME_REQUIRED · INVALID_AMOUNT(422).
        부작용: 신고 갱신 + 합계 재계산 + 수정 이력 추가 + 목표 도달 시 CLOSED_GOAL.
        """
        self._verify_edit_token(report_id, edit_token)
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = participation_rules.ensure_visible_to_friend(
                self._fundings.find_by_invite_token_for_update(invite_token)
            )
            report = self._load_my_report(funding, report_id)
            participation_rules.check_reportable(funding, now)
            participation_rules.check_edit_count(report, limits)
            nickname = participation_rules.validate_nickname(request.nickname)
            participation_rules.validate_amount_range(request.amount, limits)
            total = funding.total_reported
            if report.status is ReportStatus.ACTIVE:
                total = participation_rules.recalculate_total(total, report.amount, request.amount)
            self._reports.save(
                replace(
                    report, nickname=nickname, amount=request.amount, edit_count=report.edit_count + 1, corrected_at=now
                )
            )
            self._reports.add_correction(
                CorrectionRecord(report.report_id, CorrectionKind.FRIEND_EDIT, report.amount, request.amount, now)
            )
            updated = self._close_if_goal(replace(funding, total_reported=total), now, limits)
            self._fundings.save(updated)
            self._activity.record(
                log_entry(
                    now,
                    EventName.REPORT_EDITED,
                    funding.funding_id,
                    step="report",
                    amount=participation_rules.amount_ratio(request.amount, funding),
                )
            )
        return ReportUpdateResponse(report_id=report.report_id, closed=updated.status in CLOSED_STATUSES)
