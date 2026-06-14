"""Bridge to quart-httpauth.

quart-httpauth is the canonical authentication dependency. This module wraps a
view with the auth object's ``login_required`` and introspects the instance to
emit the matching OpenAPI security scheme. It duck-types the auth object so
quart-httpauth stays an optional dependency.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any


def apply_login_required(
    auth: Any, func: Any, roles: Any = None, optional: bool = False
) -> Any:
    """Wrap *func* with ``auth.login_required`` honoring roles and optional auth."""
    return auth.login_required(role=roles, optional=optional)(func)


def _scheme_for(auth: Any) -> dict[str, Any]:
    """Return the OpenAPI ``securityScheme`` object for a single auth instance."""
    header = getattr(auth, "header", None)
    if header and header.lower() != "authorization":
        scheme: dict[str, Any] = {"type": "apiKey", "in": "header", "name": header}
    else:
        scheme_name = (getattr(auth, "scheme", None) or "").lower()
        if scheme_name == "basic":
            scheme = {"type": "http", "scheme": "basic"}
        elif scheme_name:
            scheme = {"type": "http", "scheme": scheme_name}
        else:
            scheme = {"type": "http", "scheme": "bearer"}
    description = getattr(auth, "description", None)
    if description:
        scheme["description"] = description
    return scheme


def _scheme_name(scheme: dict[str, Any]) -> str:
    """Derive a stable component name (``BasicAuth``, ``BearerAuth``, ...)."""
    if scheme["type"] == "apiKey":
        return "ApiKeyAuth"
    return f"{scheme['scheme'].capitalize()}Auth"


def _members(auth: Any) -> list[Any] | None:
    """Return the sub-auths of a MultiAuth instance, or ``None`` for a single one."""
    main = getattr(auth, "main_auth", None)
    if main is None:
        return None
    additional = getattr(auth, "additional_auth", None) or []
    return [main, *additional]


def iter_security_schemes(auth: Any) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield ``(name, scheme)`` pairs for *auth* (one, or several for MultiAuth)."""
    members = _members(auth)
    targets = members if members is not None else [auth]
    for member in targets:
        scheme = _scheme_for(member)
        yield _scheme_name(scheme), scheme


def security_requirement(auth: Any) -> list[dict[str, Any]]:
    """Return the operation ``security`` requirement list for *auth*.

    Multiple schemes from a MultiAuth are emitted as alternatives (logical OR).
    """
    return [{name: []} for name, _ in iter_security_schemes(auth)]
