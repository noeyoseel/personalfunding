"""사진 처리 어댑터 테스트. 실제 Pillow로 만든 사진을 처리함."""
import io
import time

import pytest
from PIL import Image
from pillow_heif import register_heif_opener

from app.application.models import ShareError
from app.infrastructure.pillow_image_processor import PillowImageProcessor

register_heif_opener()
EXIF_ORIENTATION, EXIF_MAKE, EXIF_GPS_IFD = 0x0112, 0x010F, 0x8825


def processor(max_edge=1280, quality=85, timeout=10.0, max_pixels=40_000_000):
    return PillowImageProcessor(max_edge, quality, timeout, max_pixels, 2)


def encode(image, fmt, **kwargs):
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


def reopen(data):
    return Image.open(io.BytesIO(data))


def test_jpeg_with_exif_is_reencoded_without_any_metadata_and_rotated():
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6  # 시계 방향 90도 회전 필요
    exif[EXIF_MAKE] = "SecretCamera"
    source = encode(Image.new("RGB", (400, 200), (200, 10, 10)), "JPEG", exif=exif.tobytes())
    result = processor().process(source)
    out = reopen(result.content)
    assert out.format == "JPEG" and (out.width, out.height) == (200, 400)  # 방향이 화소에 반영됨
    assert len(out.getexif()) == 0 and b"SecretCamera" not in result.content
    assert "icc_profile" not in out.info and "xmp" not in out.info
    assert (result.width, result.height, result.byte_size) == (200, 400, len(result.content))


def test_long_edge_is_reduced_keeping_ratio_and_small_images_are_not_enlarged():
    big = processor(max_edge=100).process(encode(Image.new("RGB", (400, 200)), "PNG"))
    assert (big.width, big.height) == (100, 50)
    small = processor().process(encode(Image.new("RGB", (30, 20)), "PNG"))
    assert (small.width, small.height) == (30, 20)


def test_png_with_transparency_is_flattened_onto_white():
    source = encode(Image.new("RGBA", (20, 20), (0, 0, 0, 0)), "PNG")
    pixel = reopen(processor().process(source).content).getpixel((5, 5))
    assert all(channel >= 250 for channel in pixel)


def test_webp_and_heic_are_accepted():
    image = Image.new("RGB", (64, 48), (10, 120, 200))
    for fmt in ("WEBP", "HEIF"):
        result = processor().process(encode(image, fmt))
        assert reopen(result.content).format == "JPEG" and (result.width, result.height) == (64, 48)


@pytest.mark.parametrize("content", [b"", b"not an image", b"\xff\xd8\xff garbage", b"GIF89a" + b"\x00" * 20])
def test_broken_or_unknown_content_is_unsupported(content):
    with pytest.raises(ShareError) as caught:
        processor().process(content)
    assert (caught.value.code, caught.value.status_code) == ("UNSUPPORTED_PHOTO", 422)


def test_real_format_outside_allowed_list_is_unsupported_even_with_image_extension():
    with pytest.raises(ShareError) as caught:
        processor().process(encode(Image.new("RGB", (10, 10)), "GIF"))
    assert caught.value.code == "UNSUPPORTED_PHOTO"


def test_pixel_limit_blocks_decompression_bomb_like_images():
    with pytest.raises(ShareError):
        processor(max_pixels=1000).process(encode(Image.new("RGB", (100, 100)), "PNG"))


def test_timeout_is_reported_as_unsupported_photo():
    slow = processor(timeout=0.05)
    slow._convert = lambda content: time.sleep(0.5)  # type: ignore[method-assign,assignment,return-value]
    with pytest.raises(ShareError) as caught:
        slow.process(b"x")
    assert caught.value.code == "UNSUPPORTED_PHOTO"
