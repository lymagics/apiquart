"""The async argument parser.

webargs is sync and Flask-oriented, so apiquart ships a tiny async parser that
maps an input *location* to a coroutine extracting raw data from the Quart
request, normalizes multi-valued mappings, and hands the result to Pydantic for
validation.
"""

from __future__ import annotations

from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, ValidationError
from quart import current_app, request

from .exceptions import HTTPError

try:  # ``X | Y`` unions report this origin on Python 3.10+
    from types import UnionType
except ImportError:  # pragma: no cover - Python 3.9
    UnionType = None  # type: ignore[assignment, misc]

#: Locations that arrive as a ``MultiDict``/``Headers`` mapping rather than JSON.
_MAPPING_LOCATIONS = frozenset(
    {"query", "form", "files", "form_and_files", "headers", "cookies", "path"}
)

_SEQUENCE_ORIGINS = (list, tuple, set, frozenset)


def _is_union(origin: Any) -> bool:
    return origin is Union or (UnionType is not None and origin is UnionType)


async def _raw_source(location: str) -> Any:
    """Return the raw request data for *location*."""
    if location == "json":
        return await request.get_json(silent=True)
    if location == "query":
        return request.args
    if location == "form":
        return await request.form
    if location == "files":
        return await request.files
    if location == "form_and_files":
        merged: dict[str, Any] = {}
        merged.update(await request.form)
        merged.update(await request.files)
        return merged
    if location == "headers":
        return request.headers
    if location == "cookies":
        return request.cookies
    if location == "path":
        return request.view_args or {}
    raise ValueError(f"Unknown input location: {location!r}")


def _field_is_sequence(field: Any) -> bool:
    """Return whether a Pydantic field expects a sequence value."""
    annotation = field.annotation
    origin = get_origin(annotation)
    if _is_union(origin):
        non_none = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(non_none) == 1:
            annotation = non_none[0]
            origin = get_origin(annotation)
    return origin in _SEQUENCE_ORIGINS


def _get_values(source: Any, key: str) -> list[Any]:
    """Return every value stored under *key* in a (possibly multi-valued) mapping."""
    getlist = getattr(source, "getlist", None)
    if getlist is not None:
        return list(getlist(key))
    get_all = getattr(source, "get_all", None)
    if get_all is not None:
        return list(get_all(key))
    return [source[key]]


def _normalize_mapping(model: type[BaseModel], source: Any) -> dict[str, Any]:
    """Collapse a multi-valued mapping into a dict Pydantic can validate.

    A repeated key becomes a list only when the target field is a sequence;
    otherwise the last value wins (matching webargs semantics).
    """
    data: dict[str, Any] = {}
    for name, field in model.model_fields.items():
        candidates = [name]
        if field.alias and field.alias != name:
            candidates.append(field.alias)
        for key in candidates:
            if key in source:
                values = _get_values(source, key)
                if _field_is_sequence(field):
                    data[key] = values
                else:
                    data[key] = values[-1]
                break
    return data


async def parse_request(location: str, model: type[BaseModel]) -> BaseModel:
    """Extract, normalize and validate request data for *location*.

    Returns a validated model instance, or raises :class:`HTTPError` with the
    configured validation status code (default ``422``) on failure.
    """
    source = await _raw_source(location)
    if location in _MAPPING_LOCATIONS:
        raw: Any = _normalize_mapping(model, source)
    else:
        raw = source if source is not None else {}
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        status = current_app.config.get("VALIDATION_ERROR_STATUS_CODE", 422)
        raise HTTPError(
            status,
            message="The request contains invalid data",
            detail={location: _format_errors(exc)},
            code="VALIDATION_ERROR",
        ) from exc


def _format_errors(exc: ValidationError) -> list[dict[str, Any]]:
    """Reshape ``ValidationError.errors()`` into the envelope's detail entries."""
    return [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", ""),
            "type": error.get("type", ""),
        }
        for error in exc.errors()
    ]
