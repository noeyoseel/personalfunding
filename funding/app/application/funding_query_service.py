"""펀딩 조회 유스케이스: 주인공 화면, 로그인 직후 이동 대상, share 전용 공개 요약, 사진 키 · 펀딩 존재 일괄 조회."""

from app.application.models import (
    ActiveFundingResponse,
    FundingError,
    FundingExistenceItem,
    FundingOwnerResponse,
    MyFundingItem,
    MyFundingListResponse,
    OwnerGift,
    PhotoKeyStatusItem,
    PhotoKeyStatusRequest,
    PhotoKeyStatusResponse,
    PublicSummaryResponse,
    ReceiverSummaryResponse,
    RulesSummary,
)
from app.application.ports import (
    ClockPort,
    FundingRepositoryPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    ReportRepositoryPort,
    UnitOfWorkPort,
)
from app.application.support import invite_url, photo_url, require_uuid, translate_violations
from app.domain import funding_rules
from app.domain.model import Funding, FundingStatus, LinkSettings, NextRoute, PublicSummary, RuleViolation


class FundingQueryService:
    """펀딩 조회 전용 유스케이스. 저장소를 바꾸지 않으며 측정 기록도 남기지 않음."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        reports: ReportRepositoryPort,
        receivers: ReceiverRepositoryPort,
        policy: PolicyConfigPort,
        clock: ClockPort,
        links: LinkSettings,
    ):
        self._uow = uow
        self._fundings = fundings
        self._reports = reports
        self._receivers = receivers
        self._policy = policy
        self._clock = clock
        self._links = links

    @translate_violations
    def get_owner_funding(self, member_id: str, funding_id: str) -> FundingOwnerResponse:
        """주인공 화면 값을 돌려줌(UFR-FUND-120). 모인 %는 100을 넘어도 그대로 보여 줌.

        예외: 없음 · 남의 펀딩 · 정리됨은 모두 FUNDING_NOT_FOUND.
        반환값에 받을 곳은 가림값만 담고 평문은 담지 않음.
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = funding_rules.ensure_owner(self._fundings.find(funding_id), member_id)
            receiver = self._receivers.find(funding_id)
            nicknames = self._reports.list_cheerer_nicknames(funding_id)
        view = funding_rules.build_owner_view(funding, receiver is not None, now, limits)
        gift = funding.gift
        return FundingOwnerResponse(
            funding_id=funding.funding_id,
            status=funding_rules.effective_status(funding, now),
            gift=OwnerGift(
                name=gift.name,
                price=gift.price,
                shop_url=gift.shop_url,
                photo_key=gift.photo_key,
                photo_url=photo_url(self._links, gift.photo_key),
            )
            if gift is not None and gift.name is not None  # 이름 없는 선물은 정리됨(PURGED)뿐이며 여기까지 오지 않음
            else None,
            target_amount=funding.target_amount,
            expected_friend_count=funding.expected_friend_count,
            per_person_amount=view.per_person_amount,
            total_reported=funding.total_reported,
            progress_percent=view.progress_percent,
            owner_contribution=None,
            cheer_count=funding.friend_report_count,
            cheerer_nicknames=nicknames,
            rules=RulesSummary(
                shortfall_rule=funding.rules.shortfall_rule,
                surplus_rule=funding.rules.surplus_rule,
                applied_rule=view.applied_rule,
            )
            if funding.rules
            else None,
            birthday=funding.birthday,
            deadline_at=funding.deadline_at,
            grade=funding.grade,
            invite_url=invite_url(self._links, funding.invite_token) if funding.invite_token else None,
            receiver=ReceiverSummaryResponse(type=receiver.receiver_type, masked_value=receiver.masked_value)
            if receiver
            else None,
            missing_items=view.missing_items,
            closed_at=funding.closed_at,
            correction_until=view.correction_until,
            correctable=view.correctable,
            receipt_confirmed_at=funding.receipt_confirmed_at,
        )

    def list_my_fundings(self, member_id: str) -> MyFundingListResponse:
        """주인공의 지난 · 진행 중 펀딩 목록을 돌려줌(D-09 '내 펀딩 기록').

        조건: 본인 펀딩, 작성 중 · 정리됨 제외, 최근 만든 순. 상태는 주인공 화면과 같이 마감 지남을 반영함.
        금액 · 받을 곳 · 초대 주소는 담지 않음. 없으면 빈 목록.
        """
        with self._uow.transaction():
            now = self._clock.now()
            fundings = self._fundings.find_history_by_member(member_id)
        return MyFundingListResponse(
            items=[
                MyFundingItem(
                    funding_id=funding.funding_id,
                    status=funding_rules.effective_status(funding, now),
                    gift_name=funding.gift.name if funding.gift else None,
                    deadline_at=funding.deadline_at,
                    closed_at=funding_rules.history_closed_at(funding, now),
                    receipt_confirmed_at=funding.receipt_confirmed_at,
                )
                for funding in fundings
            ]
        )

    @translate_violations
    def get_active_funding(self, member_id: str) -> ActiveFundingResponse:
        """로그인 직후 이동할 화면을 정함(S1-a). 진행 중 · 정정 가능한 종료 · 그 밖으로 나눔.

        예외: 회원 ID가 UUID가 아니면 VALIDATION_FAILED.
        """
        require_uuid(member_id, "VALIDATION_FAILED")
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            latest = self._fundings.find_latest_by_member(member_id)
        route = funding_rules.decide_next_route(latest, now, limits)
        if latest is None or route is NextRoute.GIFT_CREATE:
            return ActiveFundingResponse(funding_id=None, status=None, next_route=route)
        return ActiveFundingResponse(funding_id=latest.funding_id, status=latest.status, next_route=route)

    def get_public_summary_by_invite_token(self, invite_token: str) -> PublicSummaryResponse:
        """초대 토큰으로 share 전용 공개 요약을 돌려줌(S2). 없음 · 작성 중 · 정리됨이면 FUNDING_NOT_FOUND."""
        with self._uow.transaction():
            funding = self._fundings.find_by_invite_token(invite_token)
        return self._public_summary(funding)

    def get_public_summary_by_funding_id(self, funding_id: str) -> PublicSummaryResponse:
        """펀딩 ID로 share 전용 공개 요약을 돌려줌(S2). 없음 · 작성 중 · 정리됨이면 FUNDING_NOT_FOUND."""
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        with self._uow.transaction():
            funding = self._fundings.find(funding_id)
        return self._public_summary(funding)

    def _public_summary(self, funding: Funding | None) -> PublicSummaryResponse:
        """공개 요약 응답을 만듦. 멈춤이면 상태만 담음."""
        if funding is None or funding.status in (FundingStatus.DRAFT, FundingStatus.PURGED):
            raise FundingError("FUNDING_NOT_FOUND")
        try:
            summary: PublicSummary = funding_rules.build_public_summary(funding, self._clock.now())
        except RuleViolation as violation:
            raise FundingError.from_violation(violation) from violation
        return PublicSummaryResponse(
            funding_id=summary.funding_id,
            owner_member_id=summary.owner_member_id,
            invite_token=summary.invite_token,
            gift_name=summary.gift_name,
            photo_key=summary.photo_key,
            status=summary.status,
            applied_rule=summary.applied_rule_value,  # type: ignore[arg-type]  # 열거형 값만 들어옴
        )

    def get_photo_key_status(self, request: PhotoKeyStatusRequest) -> PhotoKeyStatusResponse:
        """사진 키별 참조 상태와 펀딩별 존재 여부를 한 번에 돌려줌(S2 사진 정리, X-01).

        예외: 사진 키와 펀딩 ID가 모두 비었거나 펀딩 ID에 UUID가 아닌 값이 있으면 VALIDATION_FAILED.
        """
        funding_ids = request.funding_ids or []
        if not request.photo_keys and not funding_ids:
            raise FundingError("VALIDATION_FAILED")
        if any(not funding_rules.is_valid_uuid(value) for value in funding_ids):
            raise FundingError("VALIDATION_FAILED")
        with self._uow.transaction():
            by_key = self._fundings.find_by_photo_keys(request.photo_keys) if request.photo_keys else []
            by_id = self._fundings.find_by_ids(funding_ids) if funding_ids else []
        states = funding_rules.classify_photo_keys(request.photo_keys, by_key)
        existence = funding_rules.classify_fundings(funding_ids, by_id)
        return PhotoKeyStatusResponse(
            items=[
                PhotoKeyStatusItem(
                    photo_key=state.photo_key,
                    referenced=state.referenced,
                    funding_ids=state.funding_ids,
                    funding_status=state.funding_status,
                    deleted=state.deleted,
                )
                for state in states
            ],
            fundings=[
                FundingExistenceItem(funding_id=item.funding_id, exists=item.exists, status=item.status)
                for item in existence
            ],
        )
