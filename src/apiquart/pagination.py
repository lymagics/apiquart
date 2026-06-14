"""Pagination helpers built on :class:`apiquart.models.PaginationMeta`."""

from __future__ import annotations

from .models import PaginationMeta


def pagination_builder(page: int, per_page: int, total: int) -> PaginationMeta:
    """Build a populated :class:`PaginationMeta` from the raw counters.

    :param page: the 1-based current page number.
    :param per_page: the page size.
    :param total: the total number of items across all pages.
    """
    total_pages = (total + per_page - 1) // per_page if per_page else 0
    return PaginationMeta(
        page=page,
        page_size=per_page,
        total=total,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1,
    )
