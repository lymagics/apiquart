"""Internal helpers shared across the package."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable
from functools import partial
from typing import Any, Callable

from quart.utils import run_sync


def _is_async_callable(func: Callable[..., Any]) -> bool:
    """Return whether *func* (unwrapping ``partial``) is a coroutine function."""
    while isinstance(func, partial):
        func = func.func
    if asyncio.iscoroutinefunction(func):
        return True
    call = getattr(type(func), "__call__", None)  # noqa: B004 - need the coro check
    return asyncio.iscoroutinefunction(call)


#: Matches a Quart/Werkzeug URL converter, e.g. ``<int:pet_id>`` or ``<name>``.
_RULE_PARAM_RE = re.compile(
    r"<(?:(?P<converter>[a-zA-Z_][a-zA-Z0-9_]*):)?(?P<name>[a-zA-Z_][a-zA-Z0-9_]*)>"
)


def ensure_async(func: Callable[..., Any]) -> Callable[..., Awaitable[Any]]:
    """Return *func* as an awaitable callable.

    Async callables are returned unchanged; synchronous ones are wrapped so they
    run in Quart's executor and can be awaited safely.
    """
    if _is_async_callable(func):
        return func
    return run_sync(func)


async def call_maybe_async(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Call *func* (sync or async) and await its result."""
    return await ensure_async(func)(*args, **kwargs)


def humanize(name: str) -> str:
    """Turn a view-function name into a human-readable summary.

    ``get_pet`` becomes ``Get pet``.
    """
    return name.replace("_", " ").strip().capitalize()


def openapi_path(rule: str) -> str:
    """Convert a Quart rule (``/pets/<int:pet_id>``) to OpenAPI (``/pets/{pet_id}``)."""
    return _RULE_PARAM_RE.sub(lambda match: "{" + match.group("name") + "}", rule)


def iter_path_converters(rule: str) -> list[tuple[str, str]]:
    """Yield ``(name, converter)`` pairs for each parameter in *rule*."""
    return [
        (match.group("name"), match.group("converter") or "default")
        for match in _RULE_PARAM_RE.finditer(rule)
    ]
