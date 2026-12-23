import base64
import io

import pytest
from PIL import Image

from app.images import InvalidImageError, prepare_image


def _png(size, mode="RGBA", color=(255, 0, 0, 0)) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def _decode(data_url: str) -> Image.Image:
    prefix = "data:image/jpeg;base64,"
    assert data_url.startswith(prefix)
    return Image.open(io.BytesIO(base64.b64decode(data_url[len(prefix):])))


def test_긴_변을_줄이고_비율은_유지한다():
    prepared = prepare_image(_png((4000, 2000), "RGB", (10, 20, 30)), max_side=1000)

    assert (prepared.width, prepared.height) == (1000, 500)
    assert _decode(prepared.data_url).size == (1000, 500)


def test_작은_이미지는_키우지_않는다():
    prepared = prepare_image(_png((300, 200), "RGB", (10, 20, 30)), max_side=1000)
    assert (prepared.width, prepared.height) == (300, 200)


def test_투명_배경은_흰색으로_바꾼다():
    prepared = prepare_image(_png((10, 10)), max_side=100)
    red, green, blue = _decode(prepared.data_url).getpixel((5, 5))
    assert min(red, green, blue) > 240


def test_EXIF_방향대로_돌린다():
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    exif = image.getexif()
    exif[0x0112] = 6  # 시계 방향 90도 회전
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)

    prepared = prepare_image(buffer.getvalue(), max_side=1000)
    assert (prepared.width, prepared.height) == (100, 200)


def test_이미지가_아니면_거부한다():
    with pytest.raises(InvalidImageError):
        prepare_image(b"not an image", max_side=100)


def test_아이폰_HEIC_사진도_JPEG로_바꾼다():
    buffer = io.BytesIO()
    Image.new("RGB", (400, 300), (220, 150, 170)).save(buffer, format="HEIF")

    prepared = prepare_image(buffer.getvalue(), max_side=200)

    assert (prepared.width, prepared.height) == (200, 150)
    red, green, blue = _decode(prepared.data_url).getpixel((100, 75))
    assert abs(red - 220) < 15 and abs(green - 150) < 15 and abs(blue - 170) < 15
