"""funding 내부 API 호출 어댑터(S1-a 진행 중 펀딩 조회, S1-b 펀딩 데이터 삭제)."""
from app.application.models import FundingUnavailableError
from app.application.ports import FundingClientPort
from app.domain.member import ActiveFundingSummary

from .internal_http import InternalCallError, InternalHttpClient

ACTIVE_FUNDING_PATH = "/internal/v1/fundings/active"
MEMBER_DELETIONS_PATH = "/internal/v1/fundings/member-deletions"


class HttpFundingClient(FundingClientPort):
    """FundingClientPort를 funding 내부 HTTP API로 구현함. 실패는 모두 FundingUnavailableError로 바꿈."""

    def __init__(self, http: InternalHttpClient):
        self.http = http

    def find_active_funding(self, member_id: str) -> ActiveFundingSummary:
        """GET /internal/v1/fundings/active. 200이 아니면 조회 실패로 봄."""
        try:
            response = self.http.get_json(ACTIVE_FUNDING_PATH, {"memberId": member_id})
        except InternalCallError as error:
            raise FundingUnavailableError(error.reason) from error
        body = response.body
        if response.status_code != 200 or body is None or not isinstance(body.get("nextRoute"), str):
            raise FundingUnavailableError(f"HTTP {response.status_code}")
        return ActiveFundingSummary(funding_id=body.get("fundingId"), status=body.get("status"),
                                    funding_route=body["nextRoute"])

    def delete_member_fundings(self, member_id: str) -> int:
        """POST /internal/v1/fundings/member-deletions. 200이면 삭제된 펀딩 수를 돌려줌."""
        try:
            response = self.http.post_json(MEMBER_DELETIONS_PATH, {"memberId": member_id})
        except InternalCallError as error:
            raise FundingUnavailableError(error.reason) from error
        if response.status_code != 200:
            raise FundingUnavailableError(f"HTTP {response.status_code}")
        deleted = (response.body or {}).get("deletedCount", 0)
        return deleted if isinstance(deleted, int) else 0
