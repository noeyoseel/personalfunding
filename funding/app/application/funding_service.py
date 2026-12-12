"""펀딩 만들기 · 작성 · 열기 · 멈춤 · 되돌리기 유스케이스. 주인공이 쓰는 쓰기 흐름과 운영자 멈춤 절차를 담음."""

import logging
from dataclasses import replace

from app.application.models import (
    BurdenEstimateResponse,
    DeadlineResponse,
    DeadlineUpdateRequest,
    EventName,
    FundingCreateRequest,
    FundingCreateResponse,
    FundingError,
    FundingOpenRequest,
    FundingOpenResponse,
    FundingStatusChangeRequest,
    FundingStatusChangeResponse,
    GiftResponse,
    GiftUpdateRequest,
    RulesResponse,
    RulesUpdateRequest,
    TargetResponse,
    TargetUpdateRequest,
)
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    RepositoryConflict,
    TokenGeneratorPort,
    UnitOfWorkPort,
)
from app.application.support import invite_url, log_entry, photo_url, require_uuid, translate_violations
from app.domain import funding_rules, receiver_rules
from app.domain.model import (
    Funding,
    FundingRules,
    FundingStatus,
    Gift,
    LinkSettings,
    PolicyLimits,
    RuleViolation,
)

logger = logging.getLogger(__name__)

DRAFT_OCCASION = "BIRTHDAY"  # v0.1은 생일만 지원함(API FundingCreateRequest)


class FundingService:
    """펀딩 초안 작성부터 열기까지와 운영자 멈춤 · 되돌리기를 처리함.

    포트 구현체는 생성자로 주입받으며 직접 생성하지 않음. 조립은 app/bootstrap.py가 담당함.
    """

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        receivers: ReceiverRepositoryPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        tokens: TokenGeneratorPort,
        clock: ClockPort,
        links: LinkSettings,
    ):
        self._uow = uow
        self._fundings = fundings
        self._receivers = receivers
        self._activity = activity
        self._policy = policy
        self._tokens = tokens
        self._clock = clock
        self._links = links

    # ---------- 만들기 ----------
    @translate_violations
    def create_funding(self, member_id: str, request: FundingCreateRequest) -> tuple[FundingCreateResponse, bool]:
        """작성 중 펀딩을 만듦(UFR-FUND-005).

        반환값: (응답, 새로 만들었는지). 이미 작성 중인 초안이 있으면 그것을 돌려주며 새로 만들지 않음(200).
        예외: 진행 중 펀딩이 있으면 ACTIVE_FUNDING_EXISTS, 마지막 생일 펀딩 뒤 기간 안이면 YEARLY_LIMIT(409).
        부작용: 새로 만들면 측정 기록(FUNDING_DRAFT_CREATED)을 남김. 동시 요청은 작성 중 1건 유일 제약이 막음.
        """
        limits = self._policy.get_limits()
        try:
            with self._uow.transaction():
                existing = self._find_or_create(member_id, request, limits)
        except RepositoryConflict:
            existing = None
        if existing is None:  # 동시 요청에서 졌음: 다른 요청이 만든 초안이 있으면 그것을 돌려줌
            with self._uow.transaction():
                draft = self._fundings.find_owner_stats(member_id).draft
            if draft is None:
                raise FundingError("ACTIVE_FUNDING_EXISTS") from None
            return FundingCreateResponse(funding_id=draft.funding_id, status=draft.status), False
        funding, created = existing
        return FundingCreateResponse(funding_id=funding.funding_id, status=funding.status), created

    def _find_or_create(
        self, member_id: str, request: FundingCreateRequest, limits: PolicyLimits
    ) -> tuple[Funding, bool]:
        """트랜잭션 안에서 기존 초안을 찾고, 없으면 개설 한도를 보고 새 초안을 저장함."""
        now = self._clock.now()
        stats = self._fundings.find_owner_stats(member_id)
        if stats.draft is not None:
            return stats.draft, False
        funding_rules.check_open_limit(stats, now, limits)
        funding = Funding(
            funding_id=funding_rules.new_funding_id(),
            owner_member_id=member_id,
            occasion=request.occasion,
            owner_nickname=request.owner_nickname.strip(),
            status=FundingStatus.DRAFT,
            gift=None,
            target_amount=None,
            expected_friend_count=None,
            usual_gift_amount=None,
            rules=None,
            birthday=None,
            deadline_at=None,
            invite_token=None,
            grade=None,
            total_reported=0,
            friend_report_count=0,
            created_at=now,
            updated_at=now,
            opened_at=None,
            closed_at=None,
            receipt_confirmed_at=None,
            paused_at=None,
            status_reason=None,
        )
        self._fundings.insert(funding)
        self._activity.record(log_entry(now, EventName.DRAFT_CREATED, funding.funding_id, step="gift"))
        return funding, True

    # ---------- 선물 · 목표 ----------
    @translate_violations
    def update_gift(self, member_id: str, funding_id: str, request: GiftUpdateRequest) -> GiftResponse:
        """선물 정보를 저장함(UFR-FUND-010). 작성 중에만 가능함.

        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(409), VALIDATION_FAILED · GIFT_SOURCE_REQUIRED(422).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        with self._uow.transaction():
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            funding_rules.ensure_draft(funding)
            gift = funding_rules.validate_gift(Gift(request.name, request.price, request.shop_url, request.photo_key))
            now = self._clock.now()
            self._fundings.save(replace(funding, gift=gift, updated_at=now))
            self._activity.record(log_entry(now, EventName.GIFT_SAVED, funding_id, step="gift"))
        assert gift.name is not None  # validate_gift는 늘 이름을 채움
        return GiftResponse(
            name=gift.name,
            price=gift.price,
            shop_url=gift.shop_url,
            photo_key=gift.photo_key,
            photo_url=photo_url(self._links, gift.photo_key),
            default_target_amount=funding_rules.default_target_amount(gift.price),
        )

    @translate_violations
    def estimate_burden(
        self,
        member_id: str,
        funding_id: str,
        target_amount: int,
        friend_count: int,
        usual_gift_amount: int | None,
    ) -> BurdenEstimateResponse:
        """목표와 인원으로 1인당 예상 부담액을 계산해 돌려줌(UFR-FUND-030). 계산 규칙이며 AI가 아님.

        예외: FUNDING_NOT_FOUND, TARGET_OUT_OF_RANGE(422).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            funding = funding_rules.ensure_owner(self._fundings.find(funding_id), member_id)
            funding_rules.validate_target(target_amount, limits)
            estimate = funding_rules.estimate_burden(target_amount, friend_count, usual_gift_amount)
            self._activity.record(
                log_entry(self._clock.now(), EventName.BURDEN_ESTIMATED, funding.funding_id, step="target")
            )
        return BurdenEstimateResponse(
            target_amount=estimate.target_amount,
            friend_count=estimate.friend_count,
            per_person_amount_raw=estimate.per_person_raw,
            per_person_amount=estimate.per_person,
            guide_code="OVER_USUAL_GIFT" if estimate.over_usual_gift else None,
        )

    @translate_violations
    def update_target(self, member_id: str, funding_id: str, request: TargetUpdateRequest) -> TargetResponse:
        """목표 금액과 예상 인원을 저장함(UFR-FUND-020). 작성 중에만 가능함.

        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(409), TARGET_OUT_OF_RANGE(422).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            funding_rules.ensure_draft(funding)
            target = funding_rules.validate_target(request.target_amount, limits)
            now = self._clock.now()
            self._fundings.save(
                replace(
                    funding, target_amount=target, expected_friend_count=request.expected_friend_count, updated_at=now
                )
            )
            self._activity.record(log_entry(now, EventName.TARGET_SAVED, funding_id, step="target"))
        return TargetResponse(
            target_amount=target,
            expected_friend_count=request.expected_friend_count,
            min_amount=limits.target_min_amount,
            max_amount=limits.target_max_amount,
        )

    # ---------- 기준 · 마감 ----------
    @translate_violations
    def update_rules(self, member_id: str, funding_id: str, request: RulesUpdateRequest) -> RulesResponse:
        """모자랄 때 · 남을 때 처리 기준을 저장함(UFR-FUND-040). 작성 중에만 가능함.

        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(409).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        with self._uow.transaction():
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            funding_rules.ensure_draft(funding)
            rules = FundingRules(request.shortfall_rule, request.surplus_rule)
            now = self._clock.now()
            self._fundings.save(replace(funding, rules=rules, updated_at=now))
            self._activity.record(
                log_entry(
                    now,
                    EventName.RULES_SAVED,
                    funding_id,
                    step="rules",
                    choice=f"{rules.shortfall_rule.value}/{rules.surplus_rule.value}",
                )
            )
        return RulesResponse(shortfall_rule=rules.shortfall_rule, surplus_rule=rules.surplus_rule)

    @translate_violations
    def update_deadline(self, member_id: str, funding_id: str, request: DeadlineUpdateRequest) -> DeadlineResponse:
        """생일 날짜와 마감 시각을 저장함(UFR-FUND-060). 작성 중에만 가능함.

        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(409), BIRTHDAY_PASSED · BIRTHDAY_TOO_FAR ·
        DEADLINE_IN_PAST · DEADLINE_AFTER_BIRTHDAY(422).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            funding_rules.ensure_draft(funding)
            funding_rules.validate_deadline(request.birthday, request.deadline_at, now, limits)
            self._fundings.save(
                replace(funding, birthday=request.birthday, deadline_at=request.deadline_at, updated_at=now)
            )
            self._activity.record(log_entry(now, EventName.DEADLINE_SAVED, funding_id, step="deadline"))
        return DeadlineResponse(birthday=request.birthday, deadline_at=request.deadline_at)

    # ---------- 열기 ----------
    @translate_violations
    def open_funding(self, member_id: str, funding_id: str, request: FundingOpenRequest) -> FundingOpenResponse:
        """펀딩을 엶(UFR-FUND-070). 이미 열린 펀딩이면 기존 결과를 그대로 돌려줌(멱등).

        순서: 행 잠금 → 처리 기준 확인 · 빠진 항목 · 목표 범위 · 마감 재검사 → 개설 한도 → 토큰 · 등급 · OPEN 저장.
        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(종료 · 멈춤 상태), RULE_ACK_REQUIRED · MISSING_ITEMS ·
        TARGET_OUT_OF_RANGE(422), DEADLINE_PASSED · ACTIVE_FUNDING_EXISTS · YEARLY_LIMIT(409).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        try:
            with self._uow.transaction():
                now = self._clock.now()
                funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
                if funding.status is FundingStatus.OPEN:
                    return self._open_response(funding)
                funding_rules.ensure_draft(funding)
                receiver_exists = self._receivers.find(funding_id) is not None
                funding_rules.check_ready_to_open(funding, receiver_exists, request.rule_acknowledged, now, limits)
                funding_rules.check_open_limit(self._fundings.find_owner_stats(member_id), now, limits)
                assert funding.target_amount is not None
                opened = replace(
                    funding,
                    status=FundingStatus.OPEN,
                    invite_token=self._tokens.new_invite_token(),
                    grade=funding_rules.decide_grade(funding.target_amount),
                    opened_at=now,
                    updated_at=now,
                )
                self._fundings.save(opened)
                assert opened.grade is not None
                self._activity.record(
                    log_entry(now, EventName.FUNDING_OPENED, funding_id, step="open", choice=opened.grade.value)
                )
        except RepositoryConflict as conflict:  # 동시 요청이 먼저 열었음: 두 번째 방어선(유일 제약)
            raise FundingError("ACTIVE_FUNDING_EXISTS") from conflict
        return self._open_response(opened)

    def _open_response(self, funding: Funding) -> FundingOpenResponse:
        """열린 펀딩의 열기 응답을 만듦."""
        assert funding.invite_token is not None and funding.grade is not None and funding.opened_at is not None
        return FundingOpenResponse(
            funding_id=funding.funding_id,
            status=funding.status,
            invite_token=funding.invite_token,
            invite_url=invite_url(self._links, funding.invite_token),
            grade=funding.grade,
            opened_at=funding.opened_at,
        )

    # ---------- 운영자 멈춤 · 되돌리기 ----------
    @translate_violations
    def pause(
        self, funding_id: str, operator_id: str, request: FundingStatusChangeRequest
    ) -> FundingStatusChangeResponse:
        """운영자가 진행 중 펀딩을 멈춤(UFR-FUND-110). 받을 곳을 가리고 삭제 기한을 정함.

        예외: FUNDING_NOT_FOUND, FUNDING_NOT_OPEN(409). 이미 멈춘 펀딩은 기존 결과를 200으로 돌려줌(멱등).
        부작용: 상태 PAUSED, 이유 코드 저장(자유 메모는 저장하지 않음), 운영 로그에 운영자 ID와 펀딩 ID를 남김.
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = self._fundings.find_for_update(funding_id)
            if funding is None or funding.status is FundingStatus.PURGED:
                raise RuleViolation("FUNDING_NOT_FOUND")
            if funding.status is FundingStatus.PAUSED:  # 이미 멈춤: 기존 결과를 그대로 돌려줌(멱등)
                assert funding.paused_at is not None
                return FundingStatusChangeResponse(
                    funding_id=funding_id, status=FundingStatus.PAUSED, changed_at=funding.paused_at
                )
            funding_rules.check_pause(funding)
            self._fundings.save(
                replace(funding, status=FundingStatus.PAUSED, paused_at=now, status_reason=request.reason_code)
            )
            self._receivers.hide(funding_id, receiver_rules.delete_due_at(now, limits))
            self._activity.record(
                log_entry(now, EventName.FUNDING_PAUSED, funding_id, step="operator", choice=request.reason_code)
            )
        logger.info("펀딩 멈춤 operator=%s funding=%s reason=%s", operator_id, funding_id, request.reason_code)
        return FundingStatusChangeResponse(funding_id=funding_id, status=FundingStatus.PAUSED, changed_at=now)

    @translate_violations
    def resume(
        self, funding_id: str, operator_id: str, request: FundingStatusChangeRequest
    ) -> FundingStatusChangeResponse:
        """운영자가 멈춘 펀딩을 되돌림. 마감 전이어야 하며 받을 곳을 다시 보이게 함.

        예외: FUNDING_NOT_FOUND, FUNDING_NOT_PAUSED · DEADLINE_PASSED(409).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        with self._uow.transaction():
            now = self._clock.now()
            funding = self._fundings.find_for_update(funding_id)
            if funding is None or funding.status is FundingStatus.PURGED:
                raise RuleViolation("FUNDING_NOT_FOUND")
            funding_rules.check_resume(funding, now)
            self._fundings.save(
                replace(funding, status=FundingStatus.OPEN, paused_at=None, status_reason=request.reason_code)
            )
            self._receivers.show(funding_id)
            self._activity.record(
                log_entry(now, EventName.FUNDING_RESUMED, funding_id, step="operator", choice=request.reason_code)
            )
        logger.info("펀딩 되돌림 operator=%s funding=%s reason=%s", operator_id, funding_id, request.reason_code)
        return FundingStatusChangeResponse(funding_id=funding_id, status=FundingStatus.OPEN, changed_at=now)
