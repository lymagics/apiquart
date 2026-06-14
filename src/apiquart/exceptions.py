"""The HTTP error type and the JSON error envelope.

Every error surfaced by apiquart — validation failures, ``abort()`` calls, and
Quart's own ``HTTPException`` instances — is rendered through a single envelope
so clients always see one shape (per the project's REST design rules).
"""

from __future__ import annotations

from datetime import datetime, timezone
from http import HTTPStatus
from typing import Any


def _default_code(status_code: int) -> str:
    """Derive a stable machine code such as ``NOT_FOUND`` from a status code."""
    try:
        return HTTPStatus(status_code).name
    except ValueError:
        return "ERROR"


def _default_message(status_code: int) -> str:
    """Derive a human message such as ``Not Found`` from a status code."""
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Error"


class HTTPError(Exception):
    """An HTTP error carrying the data needed to build the JSON envelope.

    :param status_code: the HTTP status code to return.
    :param message: a human-readable message; defaults to the status phrase.
    :param detail: structured, machine-readable detail (e.g. per-field errors).
    :param headers: extra response headers.
    :param code: a stable machine code; defaults to the status name.
    """

    def __init__(
        self,
        status_code: int,
        message: str | None = None,
        detail: Any = None,
        headers: dict[str, Any] | None = None,
        code: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.message = message if message is not None else _default_message(status_code)
        self.detail = detail
        self.headers = headers or {}
        self.code = code or _default_code(status_code)
        super().__init__(self.message)


def abort(
    status_code: int,
    message: str | None = None,
    detail: Any = None,
    headers: dict[str, Any] | None = None,
    code: str | None = None,
) -> Any:
    """Raise an :class:`HTTPError`. Mirrors Quart's ``abort`` but typed for apiquart."""
    raise HTTPError(
        status_code, message=message, detail=detail, headers=headers, code=code
    )


def build_envelope(error: HTTPError, request_id: str | None = None) -> dict[str, Any]:
    """Build the canonical JSON error envelope for *error*."""
    payload: dict[str, Any] = {
        "code": error.code,
        "message": error.message,
    }
    if error.detail is not None:
        payload["detail"] = error.detail
    if request_id is not None:
        payload["requestId"] = request_id
    payload["timestamp"] = datetime.now(timezone.utc).isoformat()
    return {"error": payload}
