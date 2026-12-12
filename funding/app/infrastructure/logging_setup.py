"""로그 설정: 초대 토큰 · 수정 토큰 · 숫자 연속열이 로그에 남지 않도록 가림 필터를 붙임(NFR-12)."""

import logging
import re

_INVITE_PATH = re.compile(r"(/invitations/)[^/\s?\"']+")
_EDIT_TOKEN = re.compile(r"(?i)(x-edit-token['\"]?[:=]\s*['\"]?)[^\s'\",}]+")
_LONG_DIGITS = re.compile(r"\d{8,}")  # 계좌번호 같은 긴 숫자열
MASK = "***"


def mask_text(text: str) -> str:
    """문장에서 초대 토큰 경로 · 수정 토큰 · 긴 숫자열을 가려서 반환함."""
    masked = _INVITE_PATH.sub(rf"\1{MASK}", text)
    masked = _EDIT_TOKEN.sub(rf"\1{MASK}", masked)
    return _LONG_DIGITS.sub(MASK, masked)


class MaskingFilter(logging.Filter):
    """로그 레코드의 메시지와 문자열 인자를 가려서 다시 담는 필터. 인자 구조는 유지함(uvicorn이 인자를 풀어 씀)."""

    def filter(self, record: logging.LogRecord) -> bool:
        """메시지와 문자열 인자를 가림 처리하고 항상 통과시킴."""
        if isinstance(record.msg, str):
            record.msg = mask_text(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(mask_text(a) if isinstance(a, str) else a for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: mask_text(v) if isinstance(v, str) else v for k, v in record.args.items()}
        return True


def configure_logging(level: str) -> None:
    """루트와 uvicorn 로거에 로그 수준과 가림 필터를 적용함. 여러 번 불러도 필터는 한 번만 붙음."""
    logging.basicConfig(level=level)
    for name in ("", "uvicorn", "uvicorn.access", "uvicorn.error"):
        target = logging.getLogger(name)
        for handler in target.handlers:
            if not any(isinstance(f, MaskingFilter) for f in handler.filters):
                handler.addFilter(MaskingFilter())
