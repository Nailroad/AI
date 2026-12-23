import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

import openai
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from app.classifier import ClassificationFailedError, Classifier
from app.config import get_settings
from app.criteria import CriteriaError, CriteriaRepository
from app.images import ImageNotFoundError, InvalidImageError, S3ImageSource
from app.vision import OpenAIVisionClient, VisionIncompleteError, VisionRefusalError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 환경변수가 빠졌으면 첫 분류 요청이 아니라 시작할 때 실패시켜, 배포 헬스체크에서 걸리게 한다.
    app.dependency_overrides.get(get_classifier, get_classifier)()
    yield


app = FastAPI(title="Nailroad AI", description="네일 디자인 이미지 자동 분류 서버", lifespan=lifespan)


class ClassifyRequest(BaseModel):
    image_key: str = Field(min_length=1, max_length=1024, description="디자인 이미지의 S3 key")
    description: str | None = Field(
        default=None, max_length=2000, description="디자인 이름·설명. 행사·용도 판단에 참고한다."
    )


class ClassifyResponse(BaseModel):
    style: list[str]
    shape: list[str]
    color: list[str] = Field(description="메인 색 1개")
    hashtag: list[str]
    model: str
    attempts: int


@lru_cache
def get_classifier() -> Classifier:
    settings = get_settings()
    return Classifier(
        load_criteria=CriteriaRepository(settings).load,
        image_source=S3ImageSource(settings),
        vision=OpenAIVisionClient(settings),
        max_attempts=settings.vision_max_attempts,
        image_max_side=settings.image_max_side,
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/classify", response_model=ClassifyResponse)
def classify(request: ClassifyRequest, classifier: Classifier = Depends(get_classifier)) -> ClassifyResponse:
    try:
        result = classifier.classify(request.image_key, request.description)
    except ImageNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "이미지를 찾을 수 없습니다.")
    except InvalidImageError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error))
    except CriteriaError as error:
        logger.error("분류 기준을 읽지 못했습니다: %s", error)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "분류 기준이 준비되지 않았습니다.")
    except (ClassificationFailedError, VisionRefusalError, VisionIncompleteError) as error:
        logger.warning("분류에 실패했습니다: %s", error)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "이미지를 분류하지 못했습니다.")
    except openai.APIError as error:
        logger.error("Vision API 호출에 실패했습니다: %s", error)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Vision API 호출에 실패했습니다.")

    selection = result.selection
    return ClassifyResponse(
        style=selection.style,
        shape=selection.shape,
        color=selection.color,
        hashtag=selection.hashtag,
        model=result.model,
        attempts=result.attempts,
    )
