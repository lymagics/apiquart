"""The :class:`APIQuart` application — a thin ``quart.Quart`` subclass.

It mixes in the apiquart decorators (:class:`apiquart.scaffold.APIScaffold`),
registers the JSON error envelope, and mounts an internal blueprint serving the
OpenAPI spec and the interactive docs. Strip every apiquart feature away and you
are left with an ordinary Quart app.
"""

from __future__ import annotations

import inspect
import json
from typing import Any, Callable

import click
from quart import Blueprint, Quart, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from .exceptions import HTTPError, build_envelope
from .openapi import OpenAPIGenerator, _to_yaml
from .scaffold import APIScaffold
from .ui import render_docs, resolve_ui

_CONFIG_DEFAULTS: dict[str, Any] = {
    "DOCS_UI_SWITCHABLE": True,
    "OPENAPI_VERSION": "3.1.0",
    "SPEC_FORMAT": "json",
    "AUTO_404_RESPONSE": True,
    "AUTO_VALIDATION_ERROR_RESPONSE": True,
    "VALIDATION_ERROR_STATUS_CODE": 422,
    "JSON_ERRORS": True,
    "BASE_RESPONSE_MODEL": None,
    "SYNC_LOCAL_SPEC": False,
}


class APIQuart(APIScaffold, Quart):
    """A Quart application with input/output validation and OpenAPI docs."""

    def __init__(
        self,
        import_name: str,
        *,
        title: str = "APIQuart",
        version: str = "0.1.0",
        description: str | None = None,
        spec_path: str | None = "/openapi.json",
        docs_path: str | None = "/docs",
        docs_ui: str = "swagger_ui",
        openapi_blueprint: str = "openapi",
        **kwargs: Any,
    ) -> None:
        # Must exist before super().__init__ — Quart registers the static route,
        # which routes through our add_url_rule override.
        self._spec_revision = 0
        self._spec_cache: dict[str, Any] | None = None
        self._spec_cached_rev = -1

        self.title = title
        self.version = version
        self.description = description
        self.spec_path = spec_path
        self.docs_path = docs_path
        self.docs_ui = docs_ui
        self.openapi_blueprint_name = openapi_blueprint
        self.tags: list[Any] = []
        self.security_schemes: dict[str, dict[str, Any]] = {}
        self.spec_processors: list[Callable[[dict[str, Any]], Any]] = []
        self.error_processors: list[Callable[[dict[str, Any], HTTPError], Any]] = []

        super().__init__(import_name, **kwargs)

        for key, value in _CONFIG_DEFAULTS.items():
            self.config.setdefault(key, value)
        if spec_path:
            self.config.setdefault("SPEC_PATH", spec_path)
        if docs_path:
            self.config.setdefault("DOCS_PATH", docs_path)
        self.config.setdefault("DOCS_UI", docs_ui)

        self._register_error_handlers()
        self._register_openapi_blueprint()
        self._register_cli()

    # -- spec cache -----------------------------------------------------------

    def add_url_rule(self, *args: Any, **kwargs: Any) -> Any:
        self._spec_revision += 1
        return super().add_url_rule(*args, **kwargs)

    @property
    def spec(self) -> dict[str, Any]:
        """The lazily-built, cached OpenAPI document, rebuilt when routes change."""
        if self._spec_cache is None or self._spec_cached_rev != self._spec_revision:
            self._spec_cache = OpenAPIGenerator(self).generate()
            self._spec_cached_rev = self._spec_revision
        return self._spec_cache

    def spec_processor(
        self, func: Callable[[dict[str, Any]], Any]
    ) -> Callable[[dict[str, Any]], Any]:
        """Register a callback to post-process the spec before it is served."""
        self.spec_processors.append(func)
        self._spec_cache = None
        return func

    def error_processor(
        self, func: Callable[[dict[str, Any], HTTPError], Any]
    ) -> Callable[[dict[str, Any], HTTPError], Any]:
        """Register a callback to customize the JSON error envelope."""
        self.error_processors.append(func)
        return func

    # -- error handling -------------------------------------------------------

    def _register_error_handlers(self) -> None:
        self.register_error_handler(HTTPError, self._handle_http_error)
        self.register_error_handler(HTTPException, self._handle_werkzeug_exception)

    async def _handle_http_error(self, error: HTTPError) -> Response:
        return await self._error_response(error)

    async def _handle_werkzeug_exception(self, exc: HTTPException) -> Response:
        error = HTTPError(exc.code or 500, message=exc.description)
        return await self._error_response(error)

    async def _error_response(self, error: HTTPError) -> Response:
        request_id = request.headers.get("X-Request-ID")
        envelope = build_envelope(error, request_id)
        for processor in self.error_processors:
            result = processor(envelope, error)
            if inspect.isawaitable(result):
                result = await result
            if result is not None:
                envelope = result
        response = jsonify(envelope)
        response.status_code = error.status_code
        for key, value in error.headers.items():
            response.headers[key] = value
        return response

    # -- openapi blueprint ----------------------------------------------------

    def _register_openapi_blueprint(self) -> None:
        if not self.spec_path and not self.docs_path:
            return
        blueprint = Blueprint(
            self.openapi_blueprint_name, __name__, template_folder="templates"
        )
        if self.spec_path:
            blueprint.add_url_rule(self.spec_path, "spec", self._spec_endpoint)
        if self.docs_path:
            blueprint.add_url_rule(self.docs_path, "docs", self._docs_endpoint)
        self.register_blueprint(blueprint)

    async def _spec_endpoint(self) -> Response:
        spec = self.spec
        if self.config.get("SPEC_FORMAT") == "yaml":
            return Response(_to_yaml(spec), mimetype="application/yaml")
        return jsonify(spec)

    async def _docs_endpoint(self) -> str:
        ui_name = resolve_ui(self, request.args.get("ui"))
        spec_url = self.config.get("SPEC_PATH") or self.spec_path or "/openapi.json"
        return await render_docs(self, ui_name, spec_url)

    # -- cli ------------------------------------------------------------------

    def _register_cli(self) -> None:
        app = self

        @self.cli.command("spec")
        @click.option(
            "--output",
            "-o",
            "output_path",
            default=None,
            help="Write the spec to this file instead of stdout.",
        )
        def spec_command(output_path: str | None) -> None:
            """Print or write the application's OpenAPI spec."""
            text = json.dumps(app.spec, indent=2)
            if output_path:
                with open(output_path, "w", encoding="utf-8") as handle:
                    handle.write(text)
                click.echo(f"Wrote spec to {output_path}")
            else:
                click.echo(text)
