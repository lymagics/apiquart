"""Pydantic model bases and ready-made models.

apiquart does not ship a second schema language: schemas are plain Pydantic v2
models. :class:`BaseModel` only layers API-friendly defaults on top so that ORM
objects serialize directly and both a field's name and its alias are accepted on
input. Users may equally use a bare ``pydantic.BaseModel``.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel as _PydanticBaseModel
from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel


class BaseModel(_PydanticBaseModel):
    """A Pydantic ``BaseModel`` with apiquart's defaults."""

    model_config = ConfigDict(
        from_attributes=True,  # serialize ORM objects directly in @output
        populate_by_name=True,  # accept both field name and alias on input
    )


class CamelModel(BaseModel):
    """A :class:`BaseModel` that emits and accepts ``camelCase`` JSON keys."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        alias_generator=to_camel,
    )


class EmptyModel(BaseModel):
    """Represents an empty request or response body (e.g. for ``204``)."""


class _FileFieldMarker:
    """Marker placed in a field's metadata so the spec emits ``format: binary``."""


#: Annotate an upload field with this to document it as a binary file in OpenAPI.
FileField = Annotated[Any, _FileFieldMarker()]


class PaginationMeta(CamelModel):
    """The pagination envelope described in the REST design rules.

    Field names are ``snake_case`` in Python and ``camelCase`` in JSON.
    """

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool
