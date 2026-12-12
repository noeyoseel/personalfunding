"""문구 설정 문서(JSON) 해석. 파일 구현과 파라미터 저장소 구현이 같은 형식을 씀."""
from dataclasses import dataclass
from typing import Any

from app.application.models import ClosingCardPhrase, InviteMessage, PreviewDefaults


@dataclass(frozen=True)
class ContentBundle:
    """해석을 마친 문구 설정 묶음."""

    invite_messages: dict[str, list[InviteMessage]]
    closing_card_phrases: list[ClosingCardPhrase]
    survey_url: str
    preview_defaults: PreviewDefaults


def parse_content(document: dict[str, Any], photo_cdn_base_url: str) -> ContentBundle:
    """설정 문서를 해석해 문구 묶음으로 만듦.

    방법: 모든 초대 문구에 문서의 고정 한 줄(fixedLine)을 붙임(뺄 수 없음). 기본 이미지 주소는 사진 CDN 주소 뒤에 붙임.
    예외: 필수 키가 없거나 형식이 다르면 ValueError(어느 키인지 메시지에 포함).
    """
    try:
        fixed_line = str(document["fixedLine"])
        messages = {
            occasion: [InviteMessage(message_id=m["messageId"], kind=m["kind"], text=m["text"], fixed_line=fixed_line)
                       for m in items]
            for occasion, items in document["inviteMessages"].items()
        }
        phrases = [ClosingCardPhrase(phrase_id=p["phraseId"], text=p["text"]) for p in document["closingCardPhrases"]]
        preview = document["preview"]
        defaults = PreviewDefaults(
            service_name=preview["serviceName"], description=preview["description"],
            default_image_url=f"{photo_cdn_base_url.rstrip('/')}/{str(preview['defaultImagePath']).lstrip('/')}")
        return ContentBundle(messages, phrases, str(document["surveyUrl"]), defaults)
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"문구 설정 문서 형식 오류: {error!r}") from error
