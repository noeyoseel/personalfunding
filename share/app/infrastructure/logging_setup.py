"""로그 설정과 개인정보 마스킹 필터. 토큰·초대 토큰·사진 키 같은 값이 로그에 남지 않게 함(NFR-11)."""
import logging
import re
from re import Pattern

MASK = "***"

DEFAULT_MASK_PATTERNS: list[Pattern[str]] = [
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+"),  # Authorization 헤더의 토큰
    re.compile(r"(?i)\b(access_token|refresh_token|invite_token|inviteToken|edit_token|x-internal-token)=([^&\s]+)"),
    re.compile(r"(/(?:previews|invitations)/)[A-Za-z0-9_-]{22,64}"),  # 접근 로그 경로의 초대 토큰
    re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*"),  # JWT 모양 문자열
]


class PersonalDataMaskingFilter(logging.Filter):
    """로그 메시지에서 토큰 값을 가림.

    방법: 완성된 메시지에 패턴이 걸리면 문자열 인자를 가려 인자 구조(튜플 길이)를 유지함. uvicorn 접근 로그
    포맷터가 인자 5개를 풀어 쓰므로 인자를 비우면 안 됨. 인자만 가려서는 결과가 달라지는 경우(키 이름은 메시지에,
    값은 인자에 있음)에만 완성 메시지를 가려 인자를 비움.
    """

    def __init__(self, patterns: list[Pattern[str]] | None = None):
        super().__init__()
        self.patterns = patterns if patterns is not None else DEFAULT_MASK_PATTERNS

    def filter(self, record: logging.LogRecord) -> bool:
        """메시지를 가리고 항상 기록을 통과시킴. 가능하면 인자를 따로 가려 구조를 유지함."""
        if not record.args:
            if isinstance(record.msg, str):
                record.msg = self._mask(record.msg)
            return True
        try:
            message = record.getMessage()
        except (TypeError, ValueError):
            return True  # 형식이 틀린 로그는 로깅 모듈이 처리하도록 그대로 둠
        masked = self._mask(message)
        if masked == message:
            return True
        record.args = self._mask_arguments(record.args)
        try:
            if record.getMessage() == masked:
                return True  # 인자만 가려도 같은 결과면 인자 구조를 유지함
        except (TypeError, ValueError):
            pass
        record.msg = masked
        record.args = ()
        return True

    def _mask_arguments(self, args):
        """문자열 인자만 가려 같은 모양(튜플 또는 사전)으로 돌려줌."""
        if isinstance(args, dict):
            return {k: self._mask(v) if isinstance(v, str) else v for k, v in args.items()}
        return tuple(self._mask(a) if isinstance(a, str) else a for a in args)

    def _mask(self, text: str) -> str:
        """패턴에 걸린 값 부분만 가림(앞의 키 이름은 남김)."""
        for pattern in self.patterns:
            text = pattern.sub(self._replace, text)
        return text

    @staticmethod
    def _replace(match: re.Match[str]) -> str:
        """그룹이 있으면 키 이름(첫 그룹)을 남기고 값만 가림."""
        if match.re.groups == 0:
            return MASK
        if match.re.groups == 1:
            return f"{match.group(1)}{MASK}"
        return f"{match.group(1)}={MASK}"


def configure_logging(log_level: str) -> None:
    """루트 로거에 마스킹 필터를 달고 로그 수준을 맞춤. 같은 필터를 중복해 달지 않음."""
    root = logging.getLogger()
    root.setLevel(log_level)
    for handler in root.handlers:
        if not any(isinstance(f, PersonalDataMaskingFilter) for f in handler.filters):
            handler.addFilter(PersonalDataMaskingFilter())
    logging.getLogger("uvicorn.access").addFilter(PersonalDataMaskingFilter())  # 접근 로그 경로의 초대 토큰을 가림
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)  # 호출 주소·헤더가 INFO로 남지 않게 함
