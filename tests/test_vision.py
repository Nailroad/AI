from types import SimpleNamespace

import pytest

from app.config import Settings
from app.images import PreparedImage
from app.vision import OpenAIVisionClient, VisionIncompleteError, VisionRefusalError

IMAGE = PreparedImage("data:image/jpeg;base64,AAAA", 10, 10)


def _settings() -> Settings:
    return Settings(
        db_url="postgresql://localhost/test", db_username="u", db_password="p",
        aws_region="ap-northeast-2", s3_bucket="bucket", openai_api_key="test-key",
        vision_model="gpt-6-luna", vision_reasoning_effort="low",
    )


class FakeResponses:
    def __init__(self, response) -> None:
        self.response = response
        self.kwargs: dict | None = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def _client(response) -> tuple[OpenAIVisionClient, FakeResponses]:
    responses = FakeResponses(response)
    return OpenAIVisionClient(_settings(), client=SimpleNamespace(responses=responses)), responses


def _response(parts, status="completed", text='{"ok": true}'):
    return SimpleNamespace(
        status=status,
        incomplete_details=None,
        output=[SimpleNamespace(type="message", content=parts)],
        output_text=text,
    )


def test_이미지와_응답_형식을_담아_요청한다():
    client, responses = _client(_response([SimpleNamespace(type="output_text", text='{"ok": true}')]))

    raw = client.classify("지시문", {"type": "object"}, IMAGE, "본식 네일", [])

    assert raw == '{"ok": true}'
    kwargs = responses.kwargs
    assert kwargs["model"] == "gpt-6-luna"
    assert kwargs["instructions"] == "지시문"
    assert kwargs["reasoning"] == {"effort": "low"}
    assert kwargs["store"] is False
    assert kwargs["text"]["format"]["type"] == "json_schema"
    assert kwargs["text"]["format"]["strict"] is True
    assert kwargs["text"]["format"]["schema"] == {"type": "object"}
    content = kwargs["input"][0]["content"]
    assert content[1] == {"type": "input_image", "image_url": IMAGE.data_url, "detail": "high"}
    assert "본식 네일" in content[0]["text"]
    assert len(content) == 2


def test_재요청이면_이전_오류를_함께_보낸다():
    client, responses = _client(_response([]))

    client.classify("지시문", {}, IMAGE, None, ["hashtag: 1개 이상 골라야 합니다."])

    content = responses.kwargs["input"][0]["content"]
    assert "hashtag: 1개 이상 골라야 합니다." in content[2]["text"]


def test_분류를_거부하면_오류를_낸다():
    client, _ = _client(_response([SimpleNamespace(type="refusal", refusal="거부")]))
    with pytest.raises(VisionRefusalError, match="거부"):
        client.classify("지시문", {}, IMAGE, None, [])


def test_응답이_완성되지_않으면_오류를_낸다():
    response = _response([], status="incomplete")
    response.incomplete_details = SimpleNamespace(reason="max_output_tokens")
    client, _ = _client(response)
    with pytest.raises(VisionIncompleteError, match="max_output_tokens"):
        client.classify("지시문", {}, IMAGE, None, [])
