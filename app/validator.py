"""Vision API 응답이 분류 규칙에 맞는지 검사한다.

응답 형식(JSON Schema)으로도 대부분 막히지만, 형식 제약이 지켜지지 않거나 노출 항목이 바뀌는 경우에
대비해 서버에서 한 번 더 확인한다. 오류 문장은 재요청할 때 모델에게 그대로 전달한다.
"""

from dataclasses import dataclass

from app.criteria import Criteria, FilterType
from app.prompt import RESPONSE_KEYS


@dataclass(frozen=True)
class Selection:
    """종류별로 고른 코드. 컬러도 다른 종류와 같이 목록으로 둔다(항상 1개)."""

    style: list[str]
    shape: list[str]
    color: list[str]
    hashtag: list[str]


def validate(response: object, criteria: Criteria) -> tuple[Selection | None, list[str]]:
    """규칙에 맞으면 (선택 결과, []), 아니면 (None, 오류 목록)을 돌려준다."""
    if not isinstance(response, dict):
        return None, ["응답이 JSON 객체가 아닙니다."]

    errors: list[str] = []
    selected: dict[FilterType, list[str]] = {}

    for filter_type, key in RESPONSE_KEYS.items():
        value = response.get(key)
        if filter_type == FilterType.COLOR:
            if not isinstance(value, str) or not value:
                errors.append(f"{key}: 메인 색 코드 1개를 문자열로 골라야 합니다.")
                continue
            codes = [value]
        else:
            if not isinstance(value, list) or not all(isinstance(code, str) for code in value):
                errors.append(f"{key}: 코드 목록이어야 합니다.")
                continue
            codes = value

        if not codes:
            errors.append(f"{key}: 1개 이상 골라야 합니다.")
            continue

        allowed = set(criteria.codes_of(filter_type))
        unknown = [code for code in codes if code not in allowed]
        if unknown:
            errors.append(f"{key}: 목록에 없는 코드입니다: {', '.join(unknown)}")
            continue

        # 같은 코드가 여러 번 오면 순서를 지키며 한 번만 남긴다.
        selected[filter_type] = list(dict.fromkeys(codes))

    if errors:
        return None, errors
    return Selection(
        style=selected[FilterType.STYLE],
        shape=selected[FilterType.SHAPE],
        color=selected[FilterType.COLOR],
        hashtag=selected[FilterType.HASHTAG],
    ), []
