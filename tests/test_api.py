from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.classifier import ClassificationFailedError, ClassificationResult
from app.images import ImageNotFoundError, InvalidImageError
from app.main import app, get_classifier
from app.validator import Selection


class StubClassifier:
    def __init__(self, result=None, error=None) -> None:
        self.result = result
        self.error = error
        self.requests: list[tuple[str, str | None]] = []

    def classify(self, image_key, description=None):
        self.requests.append((image_key, description))
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def client_with():
    def make(stub):
        app.dependency_overrides[get_classifier] = lambda: stub
        return TestClient(app)

    yield make
    app.dependency_overrides.clear()


def test_분류_결과를_돌려준다(client_with):
    selection = Selection(style=["FRENCH"], shape=["ROUND"], color=["PINK"], hashtag=["SIMPLE_NAIL"])
    stub = StubClassifier(ClassificationResult(selection, "gpt-6-luna", 1))

    response = client_with(stub).post("/classify", json={"image_key": "designs/1.jpg", "description": "본식"})

    assert response.status_code == 200
    assert response.json() == {
        "style": ["FRENCH"], "shape": ["ROUND"], "color": ["PINK"], "hashtag": ["SIMPLE_NAIL"],
        "model": "gpt-6-luna", "attempts": 1,
    }
    assert stub.requests == [("designs/1.jpg", "본식")]


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (ImageNotFoundError("designs/1.jpg"), 404),
        (InvalidImageError("이미지로 읽을 수 없는 파일입니다."), 422),
        (ClassificationFailedError(["hashtag: 1개 이상 골라야 합니다."]), 502),
    ],
)
def test_오류를_상태_코드로_바꾼다(client_with, error, status_code):
    response = client_with(StubClassifier(error=error)).post("/classify", json={"image_key": "designs/1.jpg"})
    assert response.status_code == status_code


def test_이미지_key가_없으면_거부한다(client_with):
    response = client_with(StubClassifier()).post("/classify", json={"image_key": ""})
    assert response.status_code == 422


def test_헬스체크(client_with):
    assert client_with(StubClassifier()).get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("missing", [None, ""])
def test_설정이_빠지거나_비어_있으면_서버가_시작되지_않는다(monkeypatch, missing):
    from app.config import get_settings

    for name in ("DB_URL", "DB_USERNAME", "DB_PASSWORD", "AWS_REGION", "S3_BUCKET", "OPENAI_API_KEY"):
        monkeypatch.setenv(name, "set")
    if missing is None:
        monkeypatch.delenv("DB_PASSWORD")
    else:
        monkeypatch.setenv("DB_PASSWORD", missing)
    monkeypatch.chdir(Path(__file__).parent)  # 로컬 .env를 읽지 않게 한다.
    get_settings.cache_clear()
    get_classifier.cache_clear()
    try:
        with pytest.raises(ValidationError):
            with TestClient(app):
                pass
    finally:
        get_settings.cache_clear()
        get_classifier.cache_clear()
