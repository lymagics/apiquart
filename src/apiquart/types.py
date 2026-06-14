"""Dataclasses describing the OpenAPI metadata attached to view functions.

Decorators record these structures on ``view._spec``; the OpenAPI generator
reads them back. Keeping them as plain dataclasses keeps the core small and the
view function a normal Quart handler.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


@dataclass
class InputSpec:
    """One ``@app.input`` declaration."""

    schema: type[BaseModel]
    location: str
    arg_name: str
    example: Any = None
    examples: Any = None
    validation: bool = True


@dataclass
class OutputSpec:
    """The single ``@app.output`` declaration for an operation."""

    schema: type[BaseModel]
    status_code: int = 200
    description: str | None = None
    example: Any = None
    examples: Any = None
    by_alias: bool = True
    exclude_none: bool = False
    links: Any = None


@dataclass
class DocSpec:
    """Free-form OpenAPI operation metadata from ``@app.doc``."""

    summary: str | None = None
    description: str | None = None
    tags: list[Any] | None = None
    responses: dict[str, Any] | None = None
    deprecated: bool | None = None
    hide: bool = False
    operation_id: str | None = None
    security: Any = None
    external_docs: Any = None


@dataclass
class AuthSpec:
    """The ``@app.auth_required`` declaration for an operation."""

    auth: Any
    roles: Any = None
    optional: bool = False


@dataclass
class APISpec:
    """All metadata recorded on a single view function."""

    inputs: list[InputSpec] = field(default_factory=list)
    output: OutputSpec | None = None
    doc: DocSpec | None = None
    auth: AuthSpec | None = None
