"""디자인 이미지를 S3에서 읽어 Vision API에 보낼 형태로 전처리한다."""

import base64
import io
from dataclasses import dataclass
from typing import Protocol

import boto3
from botocore.exceptions import ClientError
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from app.config import Settings

# 아이폰 사진(HEIC·HEIF)도 업로드할 수 있으므로 Pillow가 읽을 수 있게 등록한다.
register_heif_opener()


class ImageNotFoundError(Exception):
    """S3에 해당 이미지가 없음"""


class InvalidImageError(Exception):
    """이미지로 읽을 수 없는 파일"""


@dataclass(frozen=True)
class PreparedImage:
    data_url: str
    width: int
    height: int


class ImageSource(Protocol):
    def fetch(self, key: str) -> bytes: ...


class S3ImageSource:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.s3_bucket
        self._client = boto3.client("s3", region_name=settings.aws_region)

    def fetch(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                raise ImageNotFoundError(key) from error
            raise
        return response["Body"].read()


def prepare_image(data: bytes, max_side: int) -> PreparedImage:
    """사진 방향을 바로잡고, 긴 변을 max_side 이하로 줄인 JPEG로 바꾼다.

    휴대폰 사진은 EXIF 방향값만 있고 픽셀은 돌아가 있지 않은 경우가 많아, 그대로 보내면
    손톱 끝 방향이 틀어져 쉐입 판정이 흔들린다.
    """
    try:
        with Image.open(io.BytesIO(data)) as opened:
            image = ImageOps.exif_transpose(opened)
            image.load()
    except (UnidentifiedImageError, OSError) as error:
        raise InvalidImageError("이미지로 읽을 수 없는 파일입니다.") from error

    image = _to_rgb(image)
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return PreparedImage(f"data:image/jpeg;base64,{encoded}", image.width, image.height)


def _to_rgb(image: Image.Image) -> Image.Image:
    # 투명 배경은 JPEG로 저장할 때 검게 변하므로 흰 배경 위에 얹는다.
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
