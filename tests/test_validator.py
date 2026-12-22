from app.validator import validate

VALID = {"style": ["FRENCH"], "shape": ["ROUND"], "color": "PINK", "hashtag": ["SIMPLE_NAIL"]}


def test_규칙에_맞으면_선택_결과를_돌려준다(criteria):
    selection, errors = validate(VALID, criteria)

    assert errors == []
    assert selection.style == ["FRENCH"]
    assert selection.color == ["PINK"]


def test_빈_카테고리는_허용하지_않는다(criteria):
    selection, errors = validate({**VALID, "hashtag": []}, criteria)

    assert selection is None
    assert errors == ["hashtag: 1개 이상 골라야 합니다."]


def test_목록에_없는_코드는_허용하지_않는다(criteria):
    selection, errors = validate({**VALID, "style": ["FRENCH", "AURORA"]}, criteria)

    assert selection is None
    assert errors == ["style: 목록에 없는 코드입니다: AURORA"]


def test_컬러는_문자열_하나여야_한다(criteria):
    _, errors = validate({**VALID, "color": ["PINK", "WHITE"]}, criteria)
    assert errors == ["color: 메인 색 코드 1개를 문자열로 골라야 합니다."]


def test_빠진_키와_잘못된_값을_모두_알려준다(criteria):
    _, errors = validate({"style": "FRENCH", "color": "PINK", "hashtag": ["SIMPLE_NAIL"]}, criteria)
    assert errors == ["style: 코드 목록이어야 합니다.", "shape: 코드 목록이어야 합니다."]


def test_중복_코드는_한_번만_남긴다(criteria):
    selection, _ = validate({**VALID, "hashtag": ["HEART_NAIL", "SIMPLE_NAIL", "HEART_NAIL"]}, criteria)
    assert selection.hashtag == ["HEART_NAIL", "SIMPLE_NAIL"]


def test_객체가_아니면_허용하지_않는다(criteria):
    assert validate(["FRENCH"], criteria) == (None, ["응답이 JSON 객체가 아닙니다."])
