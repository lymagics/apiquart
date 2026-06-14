"""The interactive-docs UI registry and dispatch.

All four UIs consume the same ``/openapi.json``, so adding a UI is only a
template plus a registry entry — the spec builder never changes. ``/docs``
resolves the UI from ``?ui=<name>`` (when switchable), then the ``docs_ui``
constructor argument / ``DOCS_UI`` config, then the ``swagger_ui`` default.
"""

from __future__ import annotations

from typing import Any

from quart import render_template

#: The supported interactive doc UIs.
SUPPORTED_UIS = ("swagger_ui", "redoc", "rapidoc", "elements")

#: name -> (template file, config key for the CDN base, default CDN base).
_REGISTRY: dict[str, tuple[str, str, str]] = {
    "swagger_ui": (
        "swagger_ui.html",
        "DOCS_CDN_SWAGGER_UI",
        "https://cdn.jsdelivr.net/npm/swagger-ui-dist",
    ),
    "redoc": (
        "redoc.html",
        "DOCS_CDN_REDOC",
        "https://cdn.jsdelivr.net/npm/redoc/bundles",
    ),
    "rapidoc": (
        "rapidoc.html",
        "DOCS_CDN_RAPIDOC",
        "https://cdn.jsdelivr.net/npm/rapidoc/dist",
    ),
    "elements": (
        "elements.html",
        "DOCS_CDN_ELEMENTS",
        "https://cdn.jsdelivr.net/npm/@stoplight/elements",
    ),
}


def resolve_ui(app: Any, requested: Any = None) -> str:
    """Pick the UI name to render, honoring ``DOCS_UI_SWITCHABLE``."""
    switchable = app.config.get("DOCS_UI_SWITCHABLE", True)
    if requested and switchable and requested in _REGISTRY:
        return requested
    configured = app.config.get("DOCS_UI") or app.docs_ui
    if configured in _REGISTRY:
        return configured
    return "swagger_ui"


async def render_docs(app: Any, ui_name: str, spec_url: str) -> str:
    """Render the selected UI's template for the given spec URL."""
    template, cdn_key, cdn_default = _REGISTRY[ui_name]
    cdn = app.config.get(cdn_key) or cdn_default
    return await render_template(template, title=app.title, spec_url=spec_url, cdn=cdn)
