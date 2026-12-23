from app.prompt import build_instructions, build_retry_text, build_schema, build_user_text


def test_응답_형식은_허용된_코드만_고르게_한다(criteria):
    schema = build_schema(criteria)

    assert schema["additionalProperties"] is False
    assert schema["required"] == ["style", "shape", "color", "hashtag"]
    assert schema["properties"]["style"]["items"]["enum"] == ["ONE_TONE", "FRENCH", "MAGNET"]
    assert schema["properties"]["style"]["minItems"] == 1
    assert schema["properties"]["hashtag"]["minItems"] == 1
    # 컬러는 메인 색 1개라 목록이 아닌 문자열 하나다.
    assert schema["properties"]["color"] == {"type": "string", "enum": ["PINK", "WHITE", "MIXED"]}


def test_지시문에_항목과_판정_기준이_모두_들어간다(criteria):
    instructions = build_instructions(criteria)

    assert "- FRENCH: 프렌치" in instructions
    assert "- HEART_NAIL: #하트네일 (무늬·모티브)" in instructions
    assert "- 프렌치·원톤 구분: 손톱 끝에 띠가 있으면 프렌치" in instructions
    assert "  예: 화이트 팁 → 프렌치" in instructions
    assert "## 공통 기준" in instructions


def test_지시문은_같은_기준이면_항상_같다(criteria):
    # 요청마다 같아야 프롬프트 캐시가 적용된다.
    assert build_instructions(criteria) == build_instructions(criteria)


def test_디자인_설명은_있을_때만_붙인다():
    assert "디자인 설명" not in build_user_text(None)
    assert "디자인 설명" not in build_user_text("   ")
    assert "본식 네일" in build_user_text(" 본식 네일 ")


def test_재요청에는_이전_오류를_알려준다():
    text = build_retry_text(["style: 1개 이상 골라야 합니다."])
    assert "- style: 1개 이상 골라야 합니다." in text
