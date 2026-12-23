from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# compose는 값이 없는 변수를 빈 문자열로 넘기므로, 빈 값도 빠진 것으로 보고 시작을 막는다.
Required = Field(min_length=1)


class Settings(BaseSettings):
    """환경변수 설정. 로컬에서는 .env를 읽는다."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 분류 기준(filter_option, filter_rule)을 읽는 PostgreSQL. BE와 같은 DB를 쓴다.
    db_url: str = Required
    db_username: str = Required
    db_password: str = Required

    # 디자인 이미지를 읽는 S3
    aws_region: str = Required
    s3_bucket: str = Required

    # OpenAI SDK는 OPENAI_API_KEY 환경변수를 직접 읽는다.
    openai_api_key: str = Required
    # 코드 수정 없이 모델을 바꿔 정확도를 비교할 수 있도록 환경변수로 둔다.
    vision_model: str = "gpt-6-luna"
    vision_reasoning_effort: str = "medium"
    # 응답이 기준에 맞지 않을 때 다시 요청하는 횟수를 포함한 최대 시도 횟수
    vision_max_attempts: int = 3

    # 전처리 후 이미지의 긴 변 최대 길이(px)
    image_max_side: int = 1536


@lru_cache
def get_settings() -> Settings:
    return Settings()
