"""The shared decorator mixin.

``APIScaffold`` holds the ``input`` / ``output`` / ``doc`` / ``auth_required``
decorators so that both :class:`apiquart.APIQuart` and
:class:`apiquart.APIBlueprint` expose the same surface. Each decorator records
metadata on ``view._spec`` and, where needed, wraps the view to parse the
request or serialize the response. A view with every decorator removed is still
a plain, working Quart handler.
"""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from pydantic import BaseModel
from quart import Response, current_app

from . import security
from .helpers import ensure_async
from .models import EmptyModel
from .parsing import parse_request
from .types import APISpec, AuthSpec, DocSpec, InputSpec, OutputSpec


def _ensure_spec(func: Callable[..., Any]) -> APISpec:
    """Return the :class:`APISpec` attached to *func*, creating it if needed."""
    spec = func.__dict__.get("_spec")
    if spec is None:
        spec = APISpec()
        func.__dict__["_spec"] = spec
    return spec


def _serialize_output(rv: Any, spec: OutputSpec) -> Any:
    """Validate and serialize a handler return value per its :class:`OutputSpec`."""
    status: Any = spec.status_code
    headers: Any = None
    obj: Any = rv
    if isinstance(rv, tuple):
        if len(rv) == 3:
            obj, status, headers = rv
        elif len(rv) == 2:
            obj, status = rv
        elif len(rv) == 1:
            obj = rv[0]

    if isinstance(obj, Response):
        return rv

    if spec.schema is EmptyModel or status == 204 or obj is None:
        body: Any = ""
    else:
        model = spec.schema.model_validate(obj)
        body = model.model_dump(
            mode="json", by_alias=spec.by_alias, exclude_none=spec.exclude_none
        )
        base_model = current_app.config.get("BASE_RESPONSE_MODEL")
        if base_model is not None:
            body = base_model.model_validate({"data": body}).model_dump(mode="json")

    if headers is not None:
        return body, status, headers
    return body, status


class APIScaffold:
    """Mixin providing the apiquart decorators."""

    def input(
        self,
        schema: type[BaseModel],
        location: str = "json",
        arg_name: str | None = None,
        *,
        example: Any = None,
        examples: Any = None,
        validation: bool = True,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Parse and validate request data, injecting the model as a kwarg."""
        target = arg_name or f"{location}_data"

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            @wraps(func)
            async def wrapper(*args: Any, **kwargs: Any) -> Any:
                kwargs[target] = await parse_request(location, schema)
                return await ensure_async(func)(*args, **kwargs)

            spec = _ensure_spec(wrapper)
            spec.inputs.insert(
                0,
                InputSpec(schema, location, target, example, examples, validation),
            )
            return wrapper

        return decorator

    def output(
        self,
        schema: type[BaseModel],
        status_code: int = 200,
        *,
        description: str | None = None,
        example: Any = None,
        examples: Any = None,
        by_alias: bool = True,
        exclude_none: bool = False,
        links: Any = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Serialize the handler's return value through *schema*."""
        output_spec = OutputSpec(
            schema,
            status_code,
            description,
            example,
            examples,
            by_alias,
            exclude_none,
            links,
        )

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            @wraps(func)
            async def wrapper(*args: Any, **kwargs: Any) -> Any:
                rv = await ensure_async(func)(*args, **kwargs)
                return _serialize_output(rv, output_spec)

            _ensure_spec(wrapper).output = output_spec
            return wrapper

        return decorator

    def doc(
        self,
        summary: str | None = None,
        description: str | None = None,
        *,
        tags: list[Any] | None = None,
        responses: dict[str, Any] | None = None,
        deprecated: bool | None = None,
        hide: bool = False,
        operation_id: str | None = None,
        security: Any = None,
        external_docs: Any = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Attach OpenAPI operation metadata (no runtime behavior)."""
        doc_spec = DocSpec(
            summary,
            description,
            tags,
            responses,
            deprecated,
            hide,
            operation_id,
            security,
            external_docs,
        )

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            _ensure_spec(func).doc = doc_spec
            return func

        return decorator

    def auth_required(
        self, auth: Any, *, roles: Any = None, optional: bool = False
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Protect the view with quart-httpauth and document the security scheme."""

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            protected = security.apply_login_required(auth, func, roles, optional)
            _ensure_spec(protected).auth = AuthSpec(auth, roles, optional)
            return protected

        return decorator
