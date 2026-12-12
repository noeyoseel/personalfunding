"""문구 설정 어댑터: 로컬·CI는 파일, 운영은 SSM Parameter Store(EXT-06)."""
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from app.application.models import ClosingCardPhrase, InviteMessage, PreviewDefaults
from app.application.ports import ClockPort, ContentSettingsPort

from .content_document import ContentBundle, parse_content

CONTENT_PARAMETER_NAME = "content"  # 파라미터 이름 = {prefix}content, 값은 파일과 같은 형식의 JSON


class _BundleContentSettings(ContentSettingsPort):
    """묶음을 받아 포트 메서드를 채우는 공통 구현. 하위 클래스가 `_bundle`을 정의함."""

    def _bundle(self) -> ContentBundle:
        raise NotImplementedError

    def invite_messages(self, occasion: str) -> list[InviteMessage]:
        """계기별 초대 문구를 반환함. 없는 계기는 빈 목록."""
        return list(self._bundle().invite_messages.get(occasion, []))

    def closing_card_phrases(self) -> list[ClosingCardPhrase]:
        """마무리 카드 인사 문구를 반환함."""
        return list(self._bundle().closing_card_phrases)

    def survey_url(self) -> str:
        """친구용 설문지 주소를 반환함."""
        return self._bundle().survey_url

    def preview_defaults(self) -> PreviewDefaults:
        """기본 카드 설정을 반환함."""
        return self._bundle().preview_defaults


class FileContentSettings(_BundleContentSettings):
    """ContentSettingsPort를 JSON 파일(CONTENT_CONFIG_PATH)로 구현함. 호출마다 파일을 읽어 수정이 바로 반영됨."""

    def __init__(self, config_path: str, photo_cdn_base_url: str):
        self.config_path, self.photo_cdn_base_url = config_path, photo_cdn_base_url

    def _bundle(self) -> ContentBundle:
        """파일을 읽어 해석함. 파일이 없거나 형식이 틀리면 예외를 전파함."""
        document = json.loads(Path(self.config_path).read_text(encoding="utf-8"))
        return parse_content(document, self.photo_cdn_base_url)


class ParameterStoreContentSettings(_BundleContentSettings):
    """ContentSettingsPort를 SSM Parameter Store로 구현함. 읽은 값은 cache_seconds 동안 메모리에 보관함."""

    def __init__(self, parameter_prefix: str, photo_cdn_base_url: str, cache_seconds: int, clock: ClockPort,
                 client_factory: Callable[[], Any]):
        self.parameter_prefix, self.photo_cdn_base_url = parameter_prefix, photo_cdn_base_url
        self.cache_seconds, self.clock, self.client_factory = cache_seconds, clock, client_factory
        self.cached: ContentBundle | None = None
        self.loaded_at: datetime | None = None

    def _bundle(self) -> ContentBundle:
        """캐시가 살아 있으면 그대로, 아니면 파라미터를 다시 읽음. 읽기 실패 시 예외를 전파함."""
        now = self.clock.now()
        if self.cached is not None and self.loaded_at is not None and \
                now - self.loaded_at < timedelta(seconds=self.cache_seconds):
            return self.cached
        response = self.client_factory().get_parameter(Name=f"{self.parameter_prefix}{CONTENT_PARAMETER_NAME}")
        self.cached = parse_content(json.loads(response["Parameter"]["Value"]), self.photo_cdn_base_url)
        self.loaded_at = now
        return self.cached
