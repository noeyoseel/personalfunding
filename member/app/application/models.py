"""member 서비스 요청·응답·오류 모델(DTO)과 공통 규약."""
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class MemberError(Exception):
    """계층 공통 오류. 오류 코드·메시지·HTTP 상태를 함께 담음.

    오류 코드: INVALID_AUTH_CODE · NICKNAME_CONSENT_REQUIRED · INVALID_REDIRECT_URI(400),
    UNAUTHORIZED · INTERNAL_TOKEN_INVALID(401), VALIDATION_FAILED(422), KAKAO_UNAVAILABLE(503)
    """

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code, self.message, self.status_code = code, message, status_code


class FundingUnavailableError(Exception):
    """funding 호출 실패(시간 초과·재시도 뒤에도 오류) 신호. 서비스가 흐름별로 대체 동작을 정함."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ApiConfig(BaseModel):
    """API 진입점 설정. bootstrap이 환경변수에서 읽어 presentation에 전달함."""

    cors_allowed_origins: list[str] = Field(default_factory=list)  # 허용 Origin 목록, 비어 있으면 CORS 미허용
    log_level: str = "INFO"


class CamelModel(BaseModel):
    """API 설계서의 camelCase 속성명과 Python snake_case 필드를 연결하는 공통 기반 모델."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ErrorDetail(CamelModel):
    """필드 단위 오류 상세."""

    field: str
    reason: str


class ErrorResponse(CamelModel):
    """공통 오류 응답 본문. API 설계서의 ErrorResponse와 필드를 일치시킴."""

    code: str
    message: str
    details: list[ErrorDetail] | None = None


class KakaoLoginRequest(CamelModel):
    """카카오 로그인 요청(POST /api/v1/members/auth/kakao)."""

    code: str = Field(min_length=1, max_length=512, description="카카오 인가 코드(로그에 남기지 않음)")
    redirect_uri: str = Field(min_length=1, max_length=512, description="인가 요청 때 쓴 redirectUri")
    state: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$", description="CSRF 방지용 state")


class KakaoLoginResponse(CamelModel):
    """카카오 로그인 결과."""

    access_token: str = Field(description="자체 토큰(JWT, sub=회원 ID)")
    token_type: str = Field(description="항상 Bearer")
    expires_in: int = Field(description="만료까지 남은 초")
    nickname: str = Field(description="카카오 닉네임(친구 화면의 주인공 이름)")
    next_route: str = Field(description="FUNDING_HOME | CLOSED_CORRECTION | GIFT_CREATE")
    funding_id: str | None = Field(default=None, description="이동 대상 펀딩 ID. GIFT_CREATE이면 null")


class DeletionRetryJobResponse(CamelModel):
    """삭제 재요청 주기 작업 처리 결과."""

    succeeded: int
    failed: int
    remaining: int


@dataclass(frozen=True)
class DeletionRetryOptions:
    """삭제 재요청 주기 작업 설정. bootstrap이 환경변수에서 읽어 주입함."""

    batch_size: int  # 한 번에 처리하는 최대 건수(100)
    alert_threshold: int  # 이 횟수 이상 실패하면 운영 알림 대상 로그(12)
