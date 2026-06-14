import pytest
from hamcrest import assert_that, equal_to, greater_than_or_equal_to, is_
from hypothesis import given
from hypothesis import strategies as st

from apiquart.pagination import pagination_builder


def test_rounds_the_total_pages_up():
    assert_that(
        pagination_builder(1, 10, 95).total_pages,
        equal_to(10),
        "95 items at 10 per page should span 10 pages",
    )


def test_flags_a_following_page_when_more_remain():
    assert_that(
        pagination_builder(2, 25, 300).has_next,
        is_(True),
        "page 2 of 12 must report a following page",
    )


def test_reports_no_previous_page_on_the_first_page():
    assert_that(
        pagination_builder(1, 7, 40).has_prev,
        is_(False),
        "the first page must report no previous page",
    )


@pytest.mark.parametrize(
    "page, per_page, total, expected",
    [(4, 5, 100, True), (1, 5, 100, False), (2, 5, 3, True)],
)
def test_flags_a_previous_page_only_after_the_first(page, per_page, total, expected):
    assert_that(
        pagination_builder(page, per_page, total).has_prev,
        equal_to(expected),
        "has_prev should be true for every page beyond the first",
    )


@given(
    page=st.integers(min_value=1, max_value=1000),
    per_page=st.integers(min_value=1, max_value=100),
    total=st.integers(min_value=0, max_value=100_000),
)
def test_never_reports_negative_total_pages(page, per_page, total):
    assert_that(
        pagination_builder(page, per_page, total).total_pages,
        greater_than_or_equal_to(0),
        "total pages must never be negative",
    )
