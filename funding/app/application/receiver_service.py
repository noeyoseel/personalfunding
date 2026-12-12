"""받을 곳 유스케이스: 주인공의 저장(암호화)과 친구에게 보여 주기(복호화). 평문은 응답과 기록에 남기지 않음."""

import json
from dataclasses import replace

from app.application.models import (
    EventName,
    InvitationReceiverResponse,
    ReceiverSummaryResponse,
    ReceiverUpdateRequest,
)
from app.application.ports import (
    ActivityLogPort,
    ClockPort,
    FundingRepositoryPort,
    KeyCipherPort,
    PolicyConfigPort,
    ReceiverRepositoryPort,
    UnitOfWorkPort,
)
from app.application.support import log_entry, require_uuid, translate_violations
from app.domain import funding_rules, participation_rules, receiver_rules
from app.domain.model import Receiver, ReceiverSecret, ReceiverType, ReceiverVisibility


def _dump_secret(secret: ReceiverSecret) -> str:
    """받을 곳 평문을 암호화 입력용 JSON 문자열로 바꿈."""
    return json.dumps(
        {
            "type": secret.receiver_type.value,
            "transferLink": secret.transfer_link,
            "bankCode": secret.bank_code,
            "accountNumber": secret.account_number,
            "holderName": secret.holder_name,
        },
        ensure_ascii=False,
    )


def _load_secret(plain_text: str) -> ReceiverSecret:
    """복호화한 JSON 문자열을 받을 곳 평문 값으로 되돌림."""
    data = json.loads(plain_text)
    return ReceiverSecret(
        ReceiverType(data["type"]), data["transferLink"], data["bankCode"], data["accountNumber"], data["holderName"]
    )


class ReceiverService:
    """받을 곳 저장 · 공개를 처리함. 암호화 포트를 지난 값만 저장소로 보냄."""

    def __init__(
        self,
        uow: UnitOfWorkPort,
        fundings: FundingRepositoryPort,
        receivers: ReceiverRepositoryPort,
        cipher: KeyCipherPort,
        activity: ActivityLogPort,
        policy: PolicyConfigPort,
        clock: ClockPort,
    ):
        self._uow = uow
        self._fundings = fundings
        self._receivers = receivers
        self._cipher = cipher
        self._activity = activity
        self._policy = policy
        self._clock = clock

    @translate_violations
    def save_receiver(self, member_id: str, funding_id: str, request: ReceiverUpdateRequest) -> ReceiverSummaryResponse:
        """받을 곳을 검사 · 암호화해 저장하고 가림값을 돌려줌(UFR-RECV-010 · 020). 작성 중에만 가능함.

        예외: FUNDING_NOT_FOUND, FUNDING_ALREADY_OPEN(409),
        INVALID_LINK · UNSUPPORTED_LINK_HOST · SELF_CHECK_REQUIRED · INVALID_ACCOUNT(422),
        암호화 서비스 오류는 StorageError(API 503).
        부작용: 암호문 · 가림값 저장(기존 값은 덮어씀), 측정 기록(종류만).
        """
        require_uuid(funding_id, "FUNDING_NOT_FOUND")
        with self._uow.transaction():
            funding = funding_rules.ensure_owner(self._fundings.find_for_update(funding_id), member_id)
            funding_rules.ensure_draft(funding)
            secret = receiver_rules.validate_receiver(
                ReceiverSecret(
                    request.type, request.transfer_link, request.bank_code, request.account_number, request.holder_name
                ),
                request.owner_confirmed,
            )
            masked = receiver_rules.mask(secret)
            now = self._clock.now()
            self._fundings.save(replace(funding, updated_at=now))  # 작성 중 마지막 수정 시각(D-14 G1)
            self._receivers.upsert(
                Receiver(
                    funding_id=funding_id,
                    receiver_type=secret.receiver_type,
                    cipher_text=self._cipher.encrypt(_dump_secret(secret)),
                    masked_value=masked,
                    visibility=ReceiverVisibility.VISIBLE,
                    delete_due_at=None,
                )
            )
            self._activity.record(
                log_entry(
                    now,
                    EventName.RECEIVER_SAVED,
                    funding_id,
                    step="receiver",
                    choice=secret.receiver_type.value,
                )
            )
        return ReceiverSummaryResponse(type=secret.receiver_type, masked_value=masked)

    @translate_violations
    def reveal_receiver(self, invite_token: str) -> InvitationReceiverResponse:
        """친구에게 받을 곳 평문 1개를 돌려줌(UFR-PART-040). 진행 중이고 받을 곳이 보일 때만 가능함.

        예외: FUNDING_UNAVAILABLE(404), FUNDING_CLOSED(409, 종료 · 마감 · 받을 곳 없음),
        PARTICIPANT_LIMIT(409, 친구 신고 수가 인원 상한에 닿음).
        부작용: 측정 기록(RECEIVER_REVEALED). 평문은 로그에 남기지 않음.
        """
        limits = self._policy.get_limits()
        with self._uow.transaction():
            now = self._clock.now()
            funding = participation_rules.ensure_visible_to_friend(self._fundings.find_by_invite_token(invite_token))
            receiver = self._receivers.find(funding.funding_id)
            receiver_rules.check_revealable(funding, receiver, now)
            participation_rules.check_participant_capacity(funding, limits)
            assert receiver is not None
            secret = receiver_rules.pick_reveal_value(_load_secret(self._cipher.decrypt(receiver.cipher_text)))
            self._activity.record(
                log_entry(
                    now,
                    EventName.RECEIVER_REVEALED,
                    funding.funding_id,
                    step="receiver",
                    choice=secret.receiver_type.value,
                )
            )
        if secret.receiver_type is ReceiverType.TRANSFER_LINK:
            return InvitationReceiverResponse(type=ReceiverType.TRANSFER_LINK, transfer_link=secret.transfer_link)
        return InvitationReceiverResponse(
            type=ReceiverType.BANK_ACCOUNT,
            bank_code=secret.bank_code,
            bank_name=receiver_rules.bank_name(secret.bank_code or ""),
            account_number=secret.account_number,
            holder_name=secret.holder_name,
            holder_name_notice_code="OWNER_ENTERED_NAME",
        )
