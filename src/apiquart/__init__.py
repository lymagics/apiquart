"""apiquart — the minimalistic API framework for Quart."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

from .app import APIQuart
from .blueprint import APIBlueprint
from .exceptions import HTTPError, abort
from .models import BaseModel, CamelModel, EmptyModel, FileField, PaginationMeta
from .pagination import pagination_builder

try:
    __version__ = _version("apiquart")
except PackageNotFoundError:  # pragma: no cover - running from an unbuilt tree
    __version__ = "0.0.0"

__all__ = [
    "APIQuart",
    "APIBlueprint",
    "BaseModel",
    "CamelModel",
    "EmptyModel",
    "FileField",
    "PaginationMeta",
    "HTTPError",
    "abort",
    "pagination_builder",
    "__version__",
]
