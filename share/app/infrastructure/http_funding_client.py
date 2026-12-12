"""funding 내부 API 호출 어댑터(S2: 공개 요약 조회, 사진 키 참조 상태 확인)."""
from typing import Any
from urllib.parse import quote

from app.application.models import FundingUnavailableError
from app.application.ports import FundingQueryPort
from app.domain.cleanup import FundingExistence, PhotoKeyStatus, PhotoKeyStatusResult
from app.domain.closing_card import FundingPublicSummary

from .internal_http import InternalCallError, InternalHttpClient

PHOTO_KEY_STATUS_PATH = "/internal/v1/fundings/photo-key-status"
STATUS_CHUNK_SIZE = 500  # funding가 한 번에 받는 최대 개수(photoKeys · fundingIds 각각)


class HttpFundingClient(FundingQueryPort):
    """FundingQueryPort를 funding 내부 HTTP API로 구현함. 응답이 없거나 5xx 등 예상 밖이면 FundingUnavailableError."""

    def __init__(self, http: InternalHttpClient):
        self.http = http

    def get_public_summary_by_funding_id(self, funding_id: str) -> FundingPublicSummary | None:
        """GET /internal/v1/fundings/{fundingId}/public-summary. 404면 None."""
        return self._get_summary(f"/internal/v1/fundings/{quote(funding_id, safe='')}/public-summary")

    def get_public_summary_by_invite_token(self, invite_token: str) -> FundingPublicSummary | None:
        """GET /internal/v1/fundings/invitations/{inviteToken}/public-summary. 404면 None."""
        return self._get_summary(
            f"/internal/v1/fundings/invitations/{quote(invite_token, safe='')}/public-summary")

    def get_photo_key_status(self, photo_keys: list[str], funding_ids: list[str]) -> PhotoKeyStatusResult:
        """사진 키·펀딩 ID를 500개씩 나눠 일괄 확인하고 결과를 합침. 둘 다 비면 호출하지 않음."""
        items: list[PhotoKeyStatus] = []
        fundings: list[FundingExistence] = []
        chunk_count = max(_chunk_count(len(photo_keys)), _chunk_count(len(funding_ids)))
        for index in range(chunk_count):
            start, end = index * STATUS_CHUNK_SIZE, (index + 1) * STATUS_CHUNK_SIZE
            body = self._post_status(photo_keys[start:end], funding_ids[start:end])
            items.extend(PhotoKeyStatus(photo_key=i["photoKey"], referenced=bool(i["referenced"]),
                                        funding_ids=list(i.get("fundingIds") or []),
                                        funding_status=i.get("fundingStatus"), deleted=bool(i.get("deleted", False)))
                         for i in body.get("items", []))
            fundings.extend(
                FundingExistence(funding_id=f["fundingId"], exists=bool(f["exists"]), status=f.get("status"))
                for f in body.get("fundings", []))
        return PhotoKeyStatusResult(items=items, fundings=fundings)

    def _get_summary(self, path: str) -> FundingPublicSummary | None:
        """공개 요약 GET 공통 처리. 200이면 변환, 404면 None, 그 밖은 조회 실패."""
        try:
            response = self.http.get_json(path)
        except InternalCallError as error:
            raise FundingUnavailableError(error.reason) from error
        if response.status_code == 404:
            return None
        if response.status_code != 200 or response.body is None:
            raise FundingUnavailableError(f"HTTP {response.status_code}")
        return self._to_summary(response.body)

    def _post_status(self, photo_keys: list[str], funding_ids: list[str]) -> dict[str, Any]:
        """photo-key-status를 1회 호출해 200 본문을 돌려줌. 응답이 없거나 200이 아니면 FundingUnavailableError."""
        try:
            response = self.http.post_json(PHOTO_KEY_STATUS_PATH, {"photoKeys": photo_keys, "fundingIds": funding_ids})
        except InternalCallError as error:
            raise FundingUnavailableError(error.reason) from error
        if response.status_code != 200 or response.body is None:
            raise FundingUnavailableError(f"HTTP {response.status_code}")
        return response.body

    @staticmethod
    def _to_summary(body: dict[str, Any]) -> FundingPublicSummary:
        """응답 본문을 도메인 공개 요약으로 바꿈. 필수 값(fundingId · status)이 없으면 조회 실패로 봄."""
        try:
            return FundingPublicSummary(
                funding_id=body["fundingId"], owner_member_id=body.get("ownerMemberId"),
                invite_token=body.get("inviteToken"), gift_name=body.get("giftName"),
                photo_key=body.get("photoKey"), status=body["status"], applied_rule=body.get("appliedRule"))
        except KeyError as error:
            raise FundingUnavailableError("공개 요약 형식 오류") from error


def _chunk_count(size: int) -> int:
    """size개를 500개씩 나눴을 때의 묶음 수(올림)."""
    return (size + STATUS_CHUNK_SIZE - 1) // STATUS_CHUNK_SIZE
