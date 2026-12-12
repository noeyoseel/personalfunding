"""사진 처리 어댑터(Pillow + pillow-heif). 메모리에서만 처리하고 디스크·로그에 바이트를 남기지 않음."""
import io
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError

from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from app.application.models import ShareError
from app.application.ports import ImageProcessorPort
from app.domain.photo import ProcessedImage

register_heif_opener()  # HEIC(아이폰 기본 사진 형식) 열기 지원

ACCEPTED_FORMATS = frozenset({"JPEG", "PNG", "WEBP", "HEIF"})  # 머리 바이트로 알아낸 실제 형식(Pillow 이름)
JPEG_MODE = "RGB"
FLATTEN_BACKGROUND = (255, 255, 255)  # 투명 부분을 흰색으로 채움


class PillowImageProcessor(ImageProcessorPort):
    """ImageProcessorPort를 Pillow로 구현함.

    처리: 실제 형식 확인 → 화소 수 상한 확인 → 촬영 방향 반영 → 긴 변 축소 → 숨은 정보 없이 JPEG 재인코딩.
    처리 시간 제한은 작업 스레드 대기 시간으로 적용함(초과하면 요청은 실패 처리, 작업 스레드는 스스로 끝남).
    """

    def __init__(self, max_long_edge: int, jpeg_quality: int, timeout_seconds: float, max_pixels: int,
                 workers: int):
        self.max_long_edge, self.jpeg_quality = max_long_edge, jpeg_quality
        self.timeout_seconds, self.max_pixels = timeout_seconds, max_pixels
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="photo")

    def process(self, content: bytes) -> ProcessedImage:
        """사진을 정리한 JPEG를 만듦. 실패·시간 초과는 모두 ShareError("UNSUPPORTED_PHOTO", 422)."""
        future = self.executor.submit(self._convert, content)
        try:
            return future.result(timeout=self.timeout_seconds)
        except FutureTimeoutError as error:
            future.cancel()
            raise self._unsupported() from error

    def _convert(self, content: bytes) -> ProcessedImage:
        """실제 변환 본문. 형식 불일치·깨진 파일·너무 큰 화소 수는 ShareError로 바꿈."""
        try:
            with Image.open(io.BytesIO(content)) as opened:
                if opened.format not in ACCEPTED_FORMATS or opened.width * opened.height > self.max_pixels:
                    raise self._unsupported()
                oriented = ImageOps.exif_transpose(opened)  # 촬영 방향을 화소에 반영(방향 정보는 새 이미지에 남지 않음)
                oriented.load()
                flattened = self._flatten(oriented)
                flattened.thumbnail((self.max_long_edge, self.max_long_edge), Image.Resampling.LANCZOS)
                output = io.BytesIO()
                flattened.save(output, format="JPEG", quality=self.jpeg_quality)  # exif·icc·xmp를 넘기지 않음
        except ShareError:
            raise
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
            raise self._unsupported() from error
        data = output.getvalue()
        return ProcessedImage(content=data, width=flattened.width, height=flattened.height, byte_size=len(data))

    @staticmethod
    def _flatten(image: Image.Image) -> Image.Image:
        """투명도·색 모드를 RGB로 맞춤. 투명 부분은 흰 배경 위에 얹음."""
        if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            background = Image.new(JPEG_MODE, rgba.size, FLATTEN_BACKGROUND)
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        return image.convert(JPEG_MODE)

    @staticmethod
    def _unsupported() -> ShareError:
        """사진 처리 실패 오류를 만듦."""
        return ShareError("UNSUPPORTED_PHOTO", "다른 사진으로 올려 주세요", 422)
