import json

import pytest

from app.classifier import ClassificationFailedError, Classifier
from tests.fakes import FakeImageSource, FakeVision

VALID = json.dumps({"style": ["FRENCH"], "shape": ["ROUND"], "color": "PINK", "hashtag": ["SIMPLE_NAIL"]})
EMPTY_HASHTAG = json.dumps({"style": ["FRENCH"], "shape": ["ROUND"], "color": "PINK", "hashtag": []})


def _classifier(criteria, vision, source=None, max_attempts=3) -> Classifier:
    return Classifier(
        load_criteria=lambda: criteria,
        image_source=source or FakeImageSource(),
        vision=vision,
        max_attempts=max_attempts,
        image_max_side=512,
    )


def test_한_번에_맞으면_바로_돌려준다(criteria):
    source = FakeImageSource()
    vision = FakeVision(VALID)

    result = _classifier(criteria, vision, source).classify("designs/1.jpg", "본식 네일")

    assert source.keys == ["designs/1.jpg"]
    assert result.selection.style == ["FRENCH"]
    assert result.selection.color == ["PINK"]
    assert result.model == "fake-model"
    assert result.attempts == 1
    assert vision.calls[0]["description"] == "본식 네일"
    assert vision.calls[0]["feedback"] == []
    assert vision.calls[0]["image"].data_url.startswith("data:image/jpeg;base64,")


def test_규칙에_맞지_않으면_오류를_알려주고_다시_요청한다(criteria):
    vision = FakeVision(EMPTY_HASHTAG, VALID)

    result = _classifier(criteria, vision).classify("designs/1.jpg")

    assert result.attempts == 2
    assert vision.calls[1]["feedback"] == ["hashtag: 1개 이상 골라야 합니다."]


def test_JSON이_아니어도_다시_요청한다(criteria):
    vision = FakeVision("not json", VALID)

    result = _classifier(criteria, vision).classify("designs/1.jpg")

    assert result.attempts == 2
    assert vision.calls[1]["feedback"] == ["응답이 올바른 JSON이 아닙니다."]


def test_끝까지_맞지_않으면_실패한다(criteria):
    vision = FakeVision(EMPTY_HASHTAG, EMPTY_HASHTAG)

    with pytest.raises(ClassificationFailedError) as raised:
        _classifier(criteria, vision, max_attempts=2).classify("designs/1.jpg")

    assert raised.value.errors == ["hashtag: 1개 이상 골라야 합니다."]
    assert len(vision.calls) == 2
