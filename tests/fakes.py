import io

from PIL import Image


def png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 100, 150)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeImageSource:
    def __init__(self, data: bytes | None = None) -> None:
        self.data = data if data is not None else png_bytes()
        self.keys: list[str] = []

    def fetch(self, key: str) -> bytes:
        self.keys.append(key)
        return self.data


class FakeVision:
    """정해 둔 응답을 차례로 돌려주고, 받은 요청을 기록한다."""

    model = "fake-model"

    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def classify(self, instructions, schema, image, description, feedback) -> str:
        self.calls.append(
            {"instructions": instructions, "schema": schema, "image": image,
             "description": description, "feedback": list(feedback)}
        )
        return self.responses.pop(0)
