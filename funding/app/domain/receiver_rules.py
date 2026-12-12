"""수취정보 도메인 규칙: 받을 곳 형식 검사 · 가림값 · 공개 조건 · 삭제 기한. 입출력 없는 순수 함수임."""

import re
from dataclasses import replace
from datetime import datetime, timedelta
from urllib.parse import ParseResult, urlparse

from . import funding_rules
from .model import (
    Funding,
    FundingStatus,
    PolicyLimits,
    Receiver,
    ReceiverSecret,
    ReceiverType,
    ReceiverVisibility,
    RuleViolation,
)

# 금융결제원 은행 코드(3자리) → 화면에 보이는 짧은 이름. 코드 체계는 외부 표준이라 설정이 아닌 참조표로 둠
BANK_NAMES: dict[str, str] = {
    "002": "산업",
    "003": "기업",
    "004": "국민",
    "007": "수협",
    "011": "농협",
    "020": "우리",
    "023": "SC제일",
    "027": "씨티",
    "031": "대구",
    "032": "부산",
    "034": "광주",
    "035": "제주",
    "037": "전북",
    "039": "경남",
    "045": "새마을금고",
    "048": "신협",
    "050": "저축은행",
    "071": "우체국",
    "081": "하나",
    "088": "신한",
    "089": "케이뱅크",
    "090": "카카오뱅크",
    "092": "토스뱅크",
}

LINK_MAX_LENGTH = 2048  # 송금 링크 길이(API ReceiverUpdateRequest)
# 받을 수 있는 송금 링크 호스트(담당자 결정 ④, 2026-12-12). toss.me는 서비스 종료로 제외, 그 밖은 계좌로 안내함
ALLOWED_TRANSFER_LINK_HOSTS: tuple[str, ...] = ("qr.kakaopay.com",)
HOLDER_NAME_MAX_LENGTH = 20  # 예금주 이름 길이(API ReceiverUpdateRequest)
LINK_MASK = "연결됨"  # 링크 가림값
MASK_LAST_DIGITS = 4  # 계좌 가림값에 보이는 끝자리 수(UFR-RECV-020)
_ACCOUNT_PATTERN = re.compile(r"^[0-9-]{6,30}$")  # 숫자와 "-"만(API ReceiverUpdateRequest)


def bank_name(bank_code: str) -> str:
    """은행 코드의 짧은 이름을 반환함. 모르는 코드는 코드 그대로 반환함."""
    return BANK_NAMES.get(bank_code, bank_code)


def validate_receiver(secret: ReceiverSecret, owner_confirmed: bool | None) -> ReceiverSecret:
    """받을 곳 입력을 검사하고 종류에 맞는 값만 남겨 반환함(UFR-RECV-010 · 020, AR-19).

    링크: 검사 순서는 형식(https) → 호스트(허용 목록) → 주인공이 직접 열어 확인했다는 표시(true).
    계좌: 은행 코드는 참조표 값, 계좌번호는 숫자와 "-"만, 예금주 이름 필수.
    예외: INVALID_LINK, UNSUPPORTED_LINK_HOST, SELF_CHECK_REQUIRED, INVALID_ACCOUNT.
    """
    if secret.receiver_type is ReceiverType.TRANSFER_LINK:
        link = (secret.transfer_link or "").strip()
        parsed = _parse_https_link(link)
        if not _is_allowed_host(parsed):
            raise RuleViolation("UNSUPPORTED_LINK_HOST")
        if owner_confirmed is not True:
            raise RuleViolation("SELF_CHECK_REQUIRED")
        return ReceiverSecret(ReceiverType.TRANSFER_LINK, link, None, None, None)
    bank_code = (secret.bank_code or "").strip()
    account = (secret.account_number or "").strip()
    holder = (secret.holder_name or "").strip()
    digits = account.replace("-", "")
    if bank_code not in BANK_NAMES or not _ACCOUNT_PATTERN.match(account) or len(digits) < 6:
        raise RuleViolation("INVALID_ACCOUNT")
    if not 1 <= len(holder) <= HOLDER_NAME_MAX_LENGTH:
        raise RuleViolation("INVALID_ACCOUNT")
    return ReceiverSecret(ReceiverType.BANK_ACCOUNT, None, bank_code, account, holder)


def _parse_https_link(link: str) -> ParseResult:
    """송금 링크 형식(길이 · 공백 · https · 호스트 · 포트 숫자)을 검사하고 나눈 결과를 반환함. 예외: INVALID_LINK."""
    if not link or len(link) > LINK_MAX_LENGTH or any(ch.isspace() for ch in link):
        raise RuleViolation("INVALID_LINK")
    try:
        parsed = urlparse(link)  # 전각 @ · 콜론 등 NFKC로 바뀌면 구분자가 되는 글자는 ValueError
    except ValueError as error:
        raise RuleViolation("INVALID_LINK") from error
    if parsed.scheme != "https" or not parsed.hostname:
        raise RuleViolation("INVALID_LINK")
    try:
        parsed.port  # 숫자가 아니거나 범위를 벗어난 포트는 형식 오류
    except ValueError as error:
        raise RuleViolation("INVALID_LINK") from error
    return parsed


def _is_allowed_host(parsed: ParseResult) -> bool:
    """호스트가 허용 목록과 정확히 같은지(대소문자 무시) 봄.

    사용자정보나 포트가 있으면 다른 곳으로 보낼 수 있어 거절함. 포트 자리가 빈 콜론(`host:`)도 포트 표시로 봄.
    """
    if parsed.username is not None or parsed.password is not None or ":" in parsed.netloc:
        return False
    return parsed.hostname in ALLOWED_TRANSFER_LINK_HOSTS


def mask(secret: ReceiverSecret) -> str:
    """주인공 화면용 가림값을 만듦. 링크는 "연결됨", 계좌는 은행 이름 + 끝 4자리."""
    if secret.receiver_type is ReceiverType.TRANSFER_LINK:
        return LINK_MASK
    digits = (secret.account_number or "").replace("-", "")
    return f"{bank_name(secret.bank_code or '')} ****{digits[-MASK_LAST_DIGITS:]}"


def check_revealable(funding: Funding, receiver: Receiver | None, now: datetime) -> None:
    """친구에게 받을 곳을 보여 줄 수 있는지 검사함. 진행 중 + 마감 전 + 받을 곳이 보이는 상태일 때만 가능.

    예외: 그 밖의 경우 FUNDING_CLOSED(받을 곳 값은 응답에 담지 않음).
    """
    status = funding_rules.effective_status(funding, now)
    if status is not FundingStatus.OPEN or receiver is None or receiver.visibility is not ReceiverVisibility.VISIBLE:
        raise RuleViolation("FUNDING_CLOSED")


def pick_reveal_value(secret: ReceiverSecret) -> ReceiverSecret:
    """친구에게 돌려줄 평문 1개를 고름. 링크가 있으면 링크만, 없으면 계좌 정보만 남김."""
    if secret.transfer_link:
        return replace(
            secret, receiver_type=ReceiverType.TRANSFER_LINK, bank_code=None, account_number=None, holder_name=None
        )
    return replace(secret, receiver_type=ReceiverType.BANK_ACCOUNT, transfer_link=None)


def delete_due_at(closed_at: datetime, limits: PolicyLimits) -> datetime:
    """받을 곳 삭제 기한(종료 · 멈춤 + receiver_delete_days일). 법률 자문 전까지 종료 규칙과 같게 둠."""
    return closed_at + timedelta(days=limits.receiver_delete_days)
