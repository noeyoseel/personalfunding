"""친구용 초대 화면 유스케이스: 초대 요약, 보탤 금액 확인, 화면 이벤트 기록.

친구 응답에는 목표 금액 · 선물 가격 · 남은 금액 · 모인 % · 다른 친구 이름과 금액이 들어가지 않음(NFR-10, ADR-017, D-04).
"""

from datetime import timedelta

from app.application.models import (
    AmountCheckRequest,
    AmountCheckResponse,
    EventName,
    InvitationEventRequest,
    InvitationGift,
    InvitationSummaryResponse,
)
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    UnitOfWorkPort,
)
from app.application.support import log_entry, photo_url, rules_summary, translate_violations
from app.domain import participation_rules
from app.domain.model import LinkSettings

AMOUNT_CHECK_WINDOW = timedelta(hours=24)  # 금액 확인 횟수를 세는 기간(ADR-017 하루 횟수 상한)


class InvitationService:
    """초대 링크로 들어온 친구에게 보여 줄 값을 만들고 화면 이벤트를 기록함."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        clock: ClockPort,
        links: LinkSettings,
    ):
        self._uow = uow
        self._fundings = fundings
        self._activity = activity
        self._policy = policy
        self._clock = clock
        self._links = links

    @translate_violations
    def get_summary(self, invite_token: str) -> InvitationSummaryResponse:
        """친구용 초대 요약을 돌려줌(UFR-PART-010).

        예외: 없음 · 작성 중 · 멈춤 · 정리됨은 구분 없이 FUNDING_UNAVAILABLE(404).
        부작용: 화면 조회 측정 기록(INVITATION_VIEWED)을 남김.
        """
        with self._uow.transaction():
            now = self._clock.now()
            funding = participation_rules.ensure_visible_to_friend(self._fundings.find_by_invite_token(invite_token))
            self._activity.record(log_entry(now, EventName.INVITATION_VIEWED, funding.funding_id, step="invitation"))
        view = participation_rules.build_invitation_view(funding, now)
        assert funding.gift is not None and funding.deadline_at is not None and funding.owner_nickname is not None
        assert funding.gift.name is not None  # 친구에게 보이는 펀딩은 연 펀딩이라 이름이 있음(PURGED만 비어 있음)
        return InvitationSummaryResponse(
            status=view.display_status.value,  # type: ignore[arg-type]  # 친구에게 보이는 3개 상태만 옴
            owner_nickname=funding.owner_nickname,
            gift=InvitationGift(
                name=funding.gift.name,
                photo_url=photo_url(self._links, funding.gift.photo_key),
                shop_url=funding.gift.shop_url,
            ),
            cheer_count=funding.friend_report_count,
            rules=rules_summary(funding, view.applied_rule),
            deadline_at=funding.deadline_at,
            recommended_amounts=view.recommended_amounts,
        )

    @translate_violations
    def check_amount(self, invite_token: str, request: AmountCheckRequest) -> AmountCheckResponse:
        """보탤 금액에 확인 창이 필요한지 한 비트로 알려 줌(UFR-PART-030, ADR-017).

        예외: FUNDING_UNAVAILABLE(404), FUNDING_CLOSED(409), INVALID_AMOUNT(422).
        부작용: 금액 확인 측정 기록(AMOUNT_CHECKED, 금액은 비율로만)을 남기고 하루 횟수에 셈.
        """
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = participation_rules.ensure_visible_to_friend(self._fundings.find_by_invite_token(invite_token))
            participation_rules.check_reportable(funding, now)
            participation_rules.validate_amount_range(request.amount, limits)
            recent = self._activity.count_since(EventName.AMOUNT_CHECKED, funding.funding_id, now - AMOUNT_CHECK_WINDOW)
            result = participation_rules.check_amount(request.amount, funding, recent, limits)
            self._activity.record(
                log_entry(
                    now,
                    EventName.AMOUNT_CHECKED,
                    funding.funding_id,
                    step="amount",
                    choice=request.method,
                    amount=participation_rules.amount_ratio(request.amount, funding),
                )
            )
        return AmountCheckResponse(needs_confirm=result.needs_confirm)

    def record_event(self, invite_token: str, request: InvitationEventRequest) -> None:
        """친구 화면 이벤트를 기록함(허용 목록 이벤트만). 없는 초대 토큰은 조용히 무시함(토큰 탐색 방지).

        부작용: 측정 기록 한 줄. 어떤 경우에도 오류를 올리지 않아 응답은 항상 202임.
        """
        with self._uow.transaction():
            funding = self._fundings.find_by_invite_token(invite_token)
            if funding is None:
                return
            self._activity.record(log_entry(self._clock.now(), request.event, funding.funding_id, step="invitation"))
