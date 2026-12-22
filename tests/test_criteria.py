import pytest

from app.criteria import CriteriaError, FilterType, build_criteria


def test_종류별로_코드와_기준을_나눈다(criteria):
    assert criteria.codes_of(FilterType.STYLE) == ["ONE_TONE", "FRENCH", "MAGNET"]
    assert criteria.codes_of(FilterType.COLOR) == ["PINK", "WHITE", "MIXED"]
    assert [rule.title for rule in criteria.rules_of(None)] == ["스타일과 해시태그 구분"]
    assert [rule.title for rule in criteria.rules_of(FilterType.STYLE)] == ["프렌치·원톤 구분"]


def test_노출_항목이_없는_종류가_있으면_분류할_수_없다():
    options = [
        ("STYLE", "ONE_TONE", "원톤", None),
        ("SHAPE", "ROUND", "라운드", None),
        ("COLOR", "PINK", "핑크", None),
    ]
    with pytest.raises(CriteriaError, match="HASHTAG"):
        build_criteria(options, [])
