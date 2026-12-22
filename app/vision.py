"""OpenAI Responses API로 이미지를 분류한다."""

from typing import Protocol

from openai import OpenAI

from app.config import Settings
from app.images import PreparedImage
from app.prompt import SCHEMA_NAME, build_retry_text, build_user_text


class VisionRefusalError(Exception):
    """모델이 분류를 거부함"""


class VisionIncompleteError(Exception):
    """응답이 끝까지 생성되지 않음(출력 길이 초과, 콘텐츠 필터 등)"""


class VisionClient(Protocol):
    model: str

    def classify(
        self,
        instructions: str,
        schema: dict,
        image: PreparedImage,
        description: str | None,
        feedback: list[str],
    ) -> str:
        """응답 JSON 문자열을 돌려준다."""
        ...


class OpenAIVisionClient:
    def __init__(self, settings: Settings, client: OpenAI | None = None) -> None:
        self.model = settings.vision_model
        self._reasoning_effort = settings.vision_reasoning_effort
        self._client = client or OpenAI(api_key=settings.openai_api_key)

    def classify(
        self,
        instructions: str,
        schema: dict,
        image: PreparedImage,
        description: str | None,
        feedback: list[str],
    ) -> str:
        content = [
            {"type": "input_text", "text": build_user_text(description)},
            # 자석광·시럽처럼 미세한 질감을 봐야 해서 높은 해상도로 보낸다.
            {"type": "input_image", "image_url": image.data_url, "detail": "high"},
        ]
        if feedback:
            content.append({"type": "input_text", "text": build_retry_text(feedback)})

        response = self._client.responses.create(
            model=self.model,
            instructions=instructions,
            input=[{"role": "user", "content": content}],
            text={
                "format": {
                    "type": "json_schema",
                    "name": SCHEMA_NAME,
                    "schema": schema,
                    "strict": True,
                }
            },
            reasoning={"effort": self._reasoning_effort},
            # 분류 결과를 OpenAI에 저장해 둘 필요가 없다.
            store=False,
        )

        if response.status == "incomplete":
            reason = getattr(response.incomplete_details, "reason", None)
            raise VisionIncompleteError(f"응답이 완성되지 않았습니다: {reason}")

        for item in response.output:
            if item.type != "message":
                continue
            for part in item.content:
                if part.type == "refusal":
                    raise VisionRefusalError(part.refusal)

        return response.output_text
