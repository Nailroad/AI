"""DB의 분류 기준(filter_option, filter_rule)을 읽는다. 이 서버는 기준을 읽기만 한다."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable

import psycopg

from app.config import Settings


class FilterType(StrEnum):
    STYLE = "STYLE"
    SHAPE = "SHAPE"
    COLOR = "COLOR"
    HASHTAG = "HASHTAG"


@dataclass(frozen=True)
class FilterOption:
    filter_type: FilterType
    code: str
    label: str
    hashtag_group: str | None


@dataclass(frozen=True)
class FilterRule:
    # None이면 여러 종류에 걸친 공통 기준
    filter_type: FilterType | None
    title: str
    criterion: str
    example: str | None


@dataclass(frozen=True)
class Criteria:
    options: tuple[FilterOption, ...]
    rules: tuple[FilterRule, ...]

    def options_of(self, filter_type: FilterType) -> list[FilterOption]:
        return [option for option in self.options if option.filter_type == filter_type]

    def codes_of(self, filter_type: FilterType) -> list[str]:
        return [option.code for option in self.options_of(filter_type)]

    def rules_of(self, filter_type: FilterType | None) -> list[FilterRule]:
        return [rule for rule in self.rules if rule.filter_type == filter_type]


class CriteriaError(Exception):
    """분류 기준이 비어 있어 분류할 수 없음. 마이그레이션이 적용되지 않았을 때 생긴다."""


def build_criteria(
    option_rows: Iterable[tuple[str, str, str, str | None]],
    rule_rows: Iterable[tuple[str | None, str, str, str | None]],
) -> Criteria:
    """DB 행을 분류 기준으로 바꾼다. 행은 이미 정렬 순서대로 들어온다."""
    options = tuple(
        FilterOption(FilterType(filter_type), code, label, hashtag_group)
        for filter_type, code, label, hashtag_group in option_rows
    )
    rules = tuple(
        FilterRule(FilterType(filter_type) if filter_type else None, title, criterion, example)
        for filter_type, title, criterion, example in rule_rows
    )
    criteria = Criteria(options, rules)
    empty = [filter_type.value for filter_type in FilterType if not criteria.codes_of(filter_type)]
    if empty:
        raise CriteriaError(f"노출 중인 필터 항목이 없는 종류가 있습니다: {', '.join(empty)}")
    return criteria


class CriteriaRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def load(self) -> Criteria:
        """노출 중인 필터 항목과 모든 판정 기준을 읽는다. 기준이 바뀌면 바로 반영되도록 요청마다 읽는다."""
        with psycopg.connect(
            self._settings.db_url,
            user=self._settings.db_username,
            password=self._settings.db_password,
        ) as connection:
            option_rows = connection.execute(
                "SELECT filter_type, code, label, hashtag_group FROM filter_option "
                "WHERE is_exposed ORDER BY filter_type, sort_order"
            ).fetchall()
            rule_rows = connection.execute(
                "SELECT filter_type, title, criterion, example FROM filter_rule ORDER BY sort_order"
            ).fetchall()
        return build_criteria(option_rows, rule_rows)
