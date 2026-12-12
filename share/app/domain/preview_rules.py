"""링크 미리보기 업무 규칙."""
from .closing_card import FundingPublicSummary
from .preview import PreviewMeta

SHOWN_STATUSES = frozenset({"OPEN", "CLOSED_GOAL", "CLOSED_DEADLINE"})  # 선물 이름·사진을 보여도 되는 상태


def default_meta(service_name: str, description: str, default_image_url: str) -> PreviewMeta:
    """기본 카드(서비스 이름과 기본 이미지만)를 만듦."""
    return PreviewMeta(title=service_name, description=description, image_url=default_image_url)


def decide_meta(summary: FundingPublicSummary | None, description: str, gift_image_url: str | None,
                fallback: PreviewMeta) -> PreviewMeta:
    """공개 요약으로 미리보기 메타를 정함.

    방법: 진행 중·종료이고 선물 이름이 있으면 제목=선물 이름, 이미지=선물 사진(없으면 기본 이미지)임.
    멈춤·요약 없음(조회 실패 포함)이면 기본 카드임. 금액·계좌·송금 링크·주인공 이름은 어떤 경우에도 넣지 않음.
    HTML 이스케이프는 문서를 그리는 쪽이 함.
    """
    if summary is None or summary.status not in SHOWN_STATUSES or not (summary.gift_name or "").strip():
        return fallback
    return PreviewMeta(title=(summary.gift_name or "").strip(), description=description,
                       image_url=gift_image_url or fallback.image_url)
