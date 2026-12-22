import pytest

from app.criteria import Criteria, build_criteria


@pytest.fixture
def criteria() -> Criteria:
    """테스트용으로 줄인 분류 기준. 실제 기준은 DB에서 읽는다."""
    options = [
        ("STYLE", "ONE_TONE", "원톤", None),
        ("STYLE", "FRENCH", "프렌치", None),
        ("STYLE", "MAGNET", "자석", None),
        ("SHAPE", "ROUND", "라운드", None),
        ("SHAPE", "SQUARE", "스퀘어", None),
        ("COLOR", "PINK", "핑크", None),
        ("COLOR", "WHITE", "화이트", None),
        ("COLOR", "MIXED", "혼합", None),
        ("HASHTAG", "SIMPLE_NAIL", "#심플네일", "MOOD"),
        ("HASHTAG", "HEART_NAIL", "#하트네일", "PATTERN"),
    ]
    rules = [
        (None, "스타일과 해시태그 구분", "전체 인상을 결정하는 대표 유형은 스타일", "캐릭터 중심 → 캐릭터"),
        ("COLOR", "메인 컬러", "대표색이 뚜렷하면 해당 색 1개로 분류", None),
        ("STYLE", "프렌치·원톤 구분", "손톱 끝에 띠가 있으면 프렌치", "화이트 팁 → 프렌치"),
    ]
    return build_criteria(options, rules)
