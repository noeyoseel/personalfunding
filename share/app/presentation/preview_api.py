"""링크 미리보기 경로(PreviewRouter). 로그인 없는 공개 경로이며 어떤 경우에도 200 HTML을 돌려줌."""
import html
from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.domain.preview import PreviewMeta

if TYPE_CHECKING:
    from app.container import ShareContainer

ROBOTS_VALUE = "noindex, nofollow"


def render_preview_html(meta: PreviewMeta) -> str:
    """미리보기 메타를 og 메타만 담은 짧은 HTML로 그림. 모든 값은 HTML 이스케이프함."""
    title, description, image = (html.escape(value, quote=True) for value in
                                 (meta.title, meta.description, meta.image_url))
    return (
        '<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8">\n'
        f'<meta property="og:title" content="{title}">\n'
        f'<meta property="og:description" content="{description}">\n'
        f'<meta property="og:image" content="{image}">\n'
        f'<meta name="robots" content="{ROBOTS_VALUE}">\n'
        f"<title>{title}</title></head><body></body></html>\n"
    )


def create_preview_router(get_container: "Callable[[], ShareContainer]") -> APIRouter:
    """초대 링크 미리보기 경로를 가진 라우터를 만듦."""
    router = APIRouter(prefix="/api/v1/share", tags=["Preview"])

    @router.get("/previews/{invite_token}", response_class=HTMLResponse, operation_id="getInvitationPreview",
                summary="초대 링크 미리보기 메타 응답(HTML)")
    def get_invitation_preview(invite_token: str) -> HTMLResponse:
        """초대 토큰의 미리보기 HTML을 돌려줌 (operationId: getInvitationPreview).

        토큰은 형식 검사를 서비스가 하도록 문자열로 받음(형식이 틀려도 기본 카드로 200 응답).
        """
        meta = get_container().preview_service.build_preview(invite_token)
        return HTMLResponse(render_preview_html(meta), headers={"X-Robots-Tag": ROBOTS_VALUE})

    return router
