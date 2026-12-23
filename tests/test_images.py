import base64
import io
import struct

import pytest
from PIL import Image

from app.images import InvalidImageError, prepare_image


def _png(size, mode="RGBA", color=(255, 0, 0, 0)) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def _s15(value: float) -> bytes:
    return struct.pack(">i", round(value * 65536))


def _xyz(x: float, y: float, z: float) -> bytes:
    return b"XYZ " + bytes(4) + _s15(x) + _s15(y) + _s15(z)


def _display_p3_icc() -> bytes:
    """아이폰 사진에 들어 있는 Display P3와 같은 원색·감마 2.2의 최소 ICC 프로파일"""
    gamma = b"curv" + bytes(4) + struct.pack(">IH", 1, 0x0233) + bytes(2)
    tags = [
        (b"wtpt", _xyz(0.9642, 1.0, 0.8249)),
        (b"rXYZ", _xyz(0.515102, 0.241196, -0.001049)),
        (b"gXYZ", _xyz(0.291965, 0.692245, 0.041885)),
        (b"bXYZ", _xyz(0.157153, 0.066561, 0.784073)),
        (b"rTRC", gamma),
        (b"gTRC", gamma),
        (b"bTRC", gamma),
    ]
    offset = 128 + 4 + 12 * len(tags)
    table = data = b""
    for signature, body in tags:
        table += signature + struct.pack(">II", offset + len(data), len(body))
        data += body + bytes(-len(body) % 4)
    body = struct.pack(">I", len(tags)) + table + data
    header = bytearray(128)
    struct.pack_into(">I", header, 0, 128 + len(body))
    header[8:12] = bytes([2, 0x10, 0, 0])
    header[12:16], header[16:20], header[20:24] = b"mntr", b"RGB ", b"XYZ "
    header[36:40] = b"acsp"
    header[68:80] = _s15(0.9642) + _s15(1.0) + _s15(0.8249)
    return bytes(header) + body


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


def test_손상된_HEIC는_입력_오류로_거부한다():
    buffer = io.BytesIO()
    Image.new("RGB", (400, 300), (220, 150, 170)).save(buffer, format="HEIF")

    with pytest.raises(InvalidImageError):
        prepare_image(buffer.getvalue()[:-1], max_side=200)


@pytest.mark.parametrize("image_format", ["PNG", "HEIF"])
def test_Display_P3_색을_sRGB로_바꾼다(image_format):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), (60, 200, 80)).save(
        buffer, format=image_format, icc_profile=_display_p3_icc()
    )

    prepared = prepare_image(buffer.getvalue(), max_side=100)

    # P3의 초록은 sRGB보다 넓어서, sRGB 값으로 옮기면 빨강·파랑이 크게 줄어든다.
    red, green, blue = _decode(prepared.data_url).getpixel((20, 20))
    assert red < 20 and green > 195 and blue < 70


def test_색_프로파일이_있어도_투명_배경은_흰색으로_바꾼다():
    buffer = io.BytesIO()
    Image.new("RGBA", (10, 10), (255, 0, 0, 0)).save(buffer, format="PNG", icc_profile=_display_p3_icc())

    prepared = prepare_image(buffer.getvalue(), max_side=100)

    red, green, blue = _decode(prepared.data_url).getpixel((5, 5))
    assert min(red, green, blue) > 240


def test_깨진_색_프로파일은_무시하고_분류를_계속한다():
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), (60, 200, 80)).save(buffer, format="PNG", icc_profile=b"broken")

    prepared = prepare_image(buffer.getvalue(), max_side=100)

    red, green, blue = _decode(prepared.data_url).getpixel((5, 5))
    assert abs(red - 60) < 5 and abs(green - 200) < 5 and abs(blue - 80) < 5
