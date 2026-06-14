"""Derive an OpenAPI 3.1 document directly from Pydantic models.

There is no apispec or marshmallow plugin: Pydantic v2 already emits
OpenAPI-3.1-compatible JSON Schema. The generator wires the metadata recorded by
the decorators into operations and hoists every model's ``$defs`` into a single,
de-duplicated ``components/schemas`` map.
"""

from __future__ import annotations

from collections.abc import Iterator
from http import HTTPStatus
from typing import Any, cast

from pydantic.json_schema import models_json_schema

from .helpers import humanize, iter_path_converters, openapi_path
from .security import iter_security_schemes, security_requirement
from .types import APISpec

_SKIP_METHODS = frozenset({"HEAD", "OPTIONS"})

#: Quart/Werkzeug converter -> OpenAPI schema for an undeclared path parameter.
_CONVERTER_SCHEMAS: dict[str, dict[str, Any]] = {
    "int": {"type": "integer"},
    "float": {"type": "number"},
    "uuid": {"type": "string", "format": "uuid"},
    "path": {"type": "string"},
    "string": {"type": "string"},
    "default": {"type": "string"},
    "any": {"type": "string"},
}

_PARAM_LOCATIONS = {
    "query": "query",
    "path": "path",
    "headers": "header",
    "cookies": "cookie",
}

_ERROR_SCHEMA = {
    "type": "object",
    "properties": {
        "error": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "detail": {},
                "requestId": {"type": "string"},
                "timestamp": {"type": "string", "format": "date-time"},
            },
            "required": ["code", "message"],
        }
    },
    "required": ["error"],
}
_ERROR_REF = {"$ref": "#/components/schemas/Error"}


def _status_description(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Response"


class OpenAPIGenerator:
    """Builds the cached OpenAPI document for an :class:`apiquart.APIQuart` app."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self._schemas: dict[str, dict[str, Any]] = {}
        self._refs: dict[tuple[type, str], str] = {}
        self._security_schemes: dict[str, dict[str, Any]] = {}

    # -- public ---------------------------------------------------------------

    def generate(self) -> dict[str, Any]:
        operations = list(self._iter_operations())
        self._build_schemas(operations)

        paths: dict[str, dict[str, Any]] = {}
        for op in operations:
            paths.setdefault(op["path"], {})[op["method"]] = self._operation(op)

        spec: dict[str, Any] = {
            "openapi": self.app.config.get("OPENAPI_VERSION", "3.1.0"),
            "info": self._info(),
            "paths": paths,
        }
        if self.app.tags:
            spec["tags"] = self.app.tags

        components = self._components()
        if components:
            spec["components"] = components

        for processor in self.app.spec_processors:
            result = processor(spec)
            if result is not None:
                spec = result

        if spec["openapi"].startswith("3.0"):
            spec = _downconvert(spec)
        return spec

    # -- collection -----------------------------------------------------------

    def _iter_operations(self) -> Iterator[dict[str, Any]]:
        skip_prefix = f"{self.app.openapi_blueprint_name}."
        for rule in self.app.url_map.iter_rules():
            endpoint = rule.endpoint
            if endpoint == "static" or endpoint.startswith(skip_prefix):
                continue
            spec, handler = self._spec_for(rule)
            if spec is not None and spec.doc is not None and spec.doc.hide:
                continue
            for method in sorted((rule.methods or set()) - _SKIP_METHODS):
                yield {
                    "path": openapi_path(rule.rule),
                    "rule": rule.rule,
                    "method": method.lower(),
                    "endpoint": endpoint,
                    "spec": spec or APISpec(),
                    "handler": handler,
                }

    def _spec_for(self, rule: Any) -> tuple[Any, Any]:
        view = self.app.view_functions.get(rule.endpoint)
        view_class = getattr(view, "view_class", None)
        if view_class is not None:
            return None, view  # methods are resolved per HTTP verb below
        return getattr(view, "_spec", None), view

    def _method_spec(self, op: dict[str, Any]) -> tuple[APISpec, Any]:
        """Resolve the per-method spec, accounting for MethodView classes."""
        view = self.app.view_functions.get(op["endpoint"])
        view_class = getattr(view, "view_class", None)
        if view_class is not None:
            handler = getattr(view_class, op["method"], None)
            spec = getattr(handler, "_spec", None) if handler else None
            return spec or APISpec(), handler or view
        return op["spec"], op["handler"]

    # -- schemas --------------------------------------------------------------

    def _build_schemas(self, operations: list[dict[str, Any]]) -> None:
        pairs: list[tuple[type, str]] = []
        seen: set[tuple[type, str]] = set()
        for op in operations:
            spec, _ = self._method_spec(op)
            for inp in spec.inputs:
                key = (inp.schema, "validation")
                if key not in seen:
                    seen.add(key)
                    pairs.append(key)
            if spec.output is not None and not self._is_empty(spec.output):
                key = (spec.output.schema, "serialization")
                if key not in seen:
                    seen.add(key)
                    pairs.append(key)
        if not pairs:
            return
        mapping, top = models_json_schema(
            cast(Any, pairs),
            ref_template="#/components/schemas/{model}",
            by_alias=True,
        )
        self._schemas.update(top.get("$defs", {}))
        for (model, mode), schema in mapping.items():
            self._refs[(model, mode)] = schema["$ref"]

    @staticmethod
    def _is_empty(output: Any) -> bool:
        from .models import EmptyModel

        return output.schema is EmptyModel or output.status_code == 204

    def _ref(self, model: type, mode: str) -> str:
        return self._refs[(model, mode)]

    def _def_for(self, model: type, mode: str) -> dict[str, Any]:
        name = self._ref(model, mode).rsplit("/", 1)[-1]
        return self._schemas.get(name, {})

    # -- operation building ---------------------------------------------------

    def _operation(self, op: dict[str, Any]) -> dict[str, Any]:
        spec, handler = self._method_spec(op)
        operation: dict[str, Any] = {
            "summary": self._summary(spec, handler),
            "operationId": self._operation_id(spec, op),
            "responses": self._responses(spec, op),
        }
        description = self._description(spec, handler)
        if description:
            operation["description"] = description

        tags = self._tags(spec, op)
        if tags:
            operation["tags"] = tags

        parameters = self._parameters(spec, op)
        if parameters:
            operation["parameters"] = parameters

        request_body = self._request_body(spec)
        if request_body is not None:
            operation["requestBody"] = request_body

        if spec.doc is not None and spec.doc.deprecated:
            operation["deprecated"] = True
        if spec.doc is not None and spec.doc.external_docs:
            operation["externalDocs"] = spec.doc.external_docs

        security = self._security(spec)
        if security is not None:
            operation["security"] = security
        return operation

    def _summary(self, spec: APISpec, handler: Any) -> str:
        if spec.doc is not None and spec.doc.summary:
            return spec.doc.summary
        return humanize(getattr(handler, "__name__", "operation"))

    def _description(self, spec: APISpec, handler: Any) -> str:
        if spec.doc is not None and spec.doc.description:
            return spec.doc.description
        doc = getattr(handler, "__doc__", None)
        return doc.strip() if doc else ""

    def _operation_id(self, spec: APISpec, op: dict[str, Any]) -> str:
        if spec.doc is not None and spec.doc.operation_id:
            return spec.doc.operation_id
        return f"{op['method']}_{op['endpoint'].replace('.', '_')}"

    def _tags(self, spec: APISpec, op: dict[str, Any]) -> list[Any]:
        if spec.doc is not None and spec.doc.tags:
            return spec.doc.tags
        if "." in op["endpoint"]:
            bp_name = op["endpoint"].rsplit(".", 1)[0]
            blueprint = self.app.blueprints.get(bp_name)
            tags = getattr(blueprint, "tags", None)
            if tags:
                return tags
        return []

    def _parameters(self, spec: APISpec, op: dict[str, Any]) -> list[Any]:
        params: list[dict[str, Any]] = []
        declared_path: set[str] = set()
        for inp in spec.inputs:
            location_in = _PARAM_LOCATIONS.get(inp.location)
            if location_in is None:
                continue
            schema = self._def_for(inp.schema, "validation")
            required = set(schema.get("required", []))
            for name, prop in schema.get("properties", {}).items():
                params.append(
                    {
                        "name": name,
                        "in": location_in,
                        "required": location_in == "path" or name in required,
                        "schema": prop,
                    }
                )
                if location_in == "path":
                    declared_path.add(name)

        for name, converter in iter_path_converters(op["rule"]):
            if name in declared_path:
                continue
            params.append(
                {
                    "name": name,
                    "in": "path",
                    "required": True,
                    "schema": _CONVERTER_SCHEMAS.get(
                        converter, _CONVERTER_SCHEMAS["default"]
                    ),
                }
            )
        return params

    def _request_body(self, spec: APISpec) -> Any:
        for inp in spec.inputs:
            if inp.location == "json":
                content: dict[str, Any] = {
                    "schema": {"$ref": self._ref(inp.schema, "validation")}
                }
                if inp.example is not None:
                    content["example"] = inp.example
                return {"required": True, "content": {"application/json": content}}
            if inp.location in ("form", "files", "form_and_files"):
                return {
                    "required": True,
                    "content": {
                        "multipart/form-data": {
                            "schema": {"$ref": self._ref(inp.schema, "validation")}
                        }
                    },
                }
        return None

    def _responses(self, spec: APISpec, op: dict[str, Any]) -> dict[str, Any]:
        responses: dict[str, Any] = {}
        if spec.output is not None:
            status = str(spec.output.status_code)
            response: dict[str, Any] = {
                "description": spec.output.description
                or _status_description(spec.output.status_code)
            }
            if not self._is_empty(spec.output):
                response["content"] = {
                    "application/json": {
                        "schema": {
                            "$ref": self._ref(spec.output.schema, "serialization")
                        }
                    }
                }
            responses[status] = response
        else:
            responses["200"] = {"description": _status_description(200)}

        config = self.app.config
        if spec.inputs and config.get("AUTO_VALIDATION_ERROR_RESPONSE", True):
            code = str(config.get("VALIDATION_ERROR_STATUS_CODE", 422))
            responses.setdefault(
                code,
                {
                    "description": "Validation error",
                    "content": {"application/json": {"schema": _ERROR_REF}},
                },
            )
        if iter_path_converters(op["rule"]) and config.get("AUTO_404_RESPONSE", True):
            responses.setdefault(
                "404",
                {
                    "description": "Not found",
                    "content": {"application/json": {"schema": _ERROR_REF}},
                },
            )

        if spec.doc is not None and spec.doc.responses:
            responses.update(spec.doc.responses)
        return responses

    def _security(self, spec: APISpec) -> Any:
        if spec.doc is not None and spec.doc.security is not None:
            return spec.doc.security
        if spec.auth is None:
            return None
        for name, scheme in iter_security_schemes(spec.auth.auth):
            self._security_schemes[name] = scheme
        return security_requirement(spec.auth.auth)

    # -- top-level pieces -----------------------------------------------------

    def _info(self) -> dict[str, Any]:
        info: dict[str, Any] = {
            "title": self.app.title,
            "version": self.app.version,
        }
        if self.app.description:
            info["description"] = self.app.description
        return info

    def _components(self) -> dict[str, Any]:
        components: dict[str, Any] = {}
        schemas = dict(self._schemas)
        # The Error schema backs every auto-generated 4xx response.
        schemas.setdefault("Error", _ERROR_SCHEMA)
        components["schemas"] = schemas

        security_schemes = dict(self._security_schemes)
        security_schemes.update(self.app.security_schemes)
        if security_schemes:
            components["securitySchemes"] = security_schemes
        return components


def _downconvert(node: Any) -> Any:
    """Best-effort OpenAPI 3.1 -> 3.0.x conversion for older tooling."""
    if isinstance(node, dict):
        # Collapse ``anyOf: [X, {"type": "null"}]`` into ``X`` plus ``nullable``.
        any_of = node.get("anyOf")
        if isinstance(any_of, list) and {"type": "null"} in any_of:
            non_null = [item for item in any_of if item != {"type": "null"}]
            if len(non_null) == 1:
                merged = {k: v for k, v in node.items() if k != "anyOf"}
                merged.update(non_null[0])
                merged["nullable"] = True
                return _downconvert(merged)
        converted: dict[str, Any] = {}
        for key, value in node.items():
            if key == "type" and isinstance(value, list):
                non_null = [item for item in value if item != "null"]
                if "null" in value:
                    converted["nullable"] = True
                converted["type"] = non_null[0] if non_null else "object"
            elif key == "examples" and isinstance(value, list):
                if value:
                    converted["example"] = value[0]
            else:
                converted[key] = _downconvert(value)
        return converted
    if isinstance(node, list):
        return [_downconvert(item) for item in node]
    return node


def _to_yaml(spec: dict[str, Any]) -> str:
    """Serialize *spec* to YAML, requiring the optional ``pyyaml`` dependency."""
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as exc:  # pragma: no cover - exercised only without pyyaml
        raise RuntimeError(
            "YAML spec output requires PyYAML. Install apiquart[yaml]."
        ) from exc
    return yaml.safe_dump(spec, sort_keys=False, allow_unicode=True)
