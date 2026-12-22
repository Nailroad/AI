"""분류 흐름: 기준 읽기 → 이미지 전처리 → Vision 1차 분석 → 결과 검증(틀리면 재요청)."""

import json
import logging
from dataclasses import dataclass
from typing import Callable

from app.criteria import Criteria
from app.images import ImageSource, prepare_image
from app.prompt import build_instructions, build_schema
from app.validator import Selection, validate
from app.vision import VisionClient

logger = logging.getLogger(__name__)


class ClassificationFailedError(Exception):
    """최대 시도 횟수 안에 규칙에 맞는 결과를 받지 못함"""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("분류 결과가 기준에 맞지 않습니다: " + "; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class ClassificationResult:
    selection: Selection
    model: str
    attempts: int


class Classifier:
    def __init__(
        self,
        load_criteria: Callable[[], Criteria],
        image_source: ImageSource,
        vision: VisionClient,
        max_attempts: int,
        image_max_side: int,
    ) -> None:
        self._load_criteria = load_criteria
        self._image_source = image_source
        self._vision = vision
        self._max_attempts = max(1, max_attempts)
        self._image_max_side = image_max_side

    def classify(self, image_key: str, description: str | None = None) -> ClassificationResult:
        criteria = self._load_criteria()
        image = prepare_image(self._image_source.fetch(image_key), self._image_max_side)
        instructions = build_instructions(criteria)
        schema = build_schema(criteria)

        feedback: list[str] = []
        for attempt in range(1, self._max_attempts + 1):
            raw = self._vision.classify(instructions, schema, image, description, feedback)
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                selection, feedback = None, ["응답이 올바른 JSON이 아닙니다."]
            else:
                selection, feedback = validate(parsed, criteria)

            if selection is not None:
                return ClassificationResult(selection, self._vision.model, attempt)
            logger.warning("분류 결과가 기준에 맞지 않아 다시 요청합니다 (시도 %d): %s", attempt, feedback)

        raise ClassificationFailedError(feedback)
