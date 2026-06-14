"""``APIBlueprint`` — a Quart ``Blueprint`` carrying the apiquart decorators."""

from __future__ import annotations

from typing import Any

from quart import Blueprint

from .scaffold import APIScaffold


class APIBlueprint(APIScaffold, Blueprint):
    """A blueprint whose routes contribute to the OpenAPI spec.

    ``tags`` default the operation tags for every route on the blueprint.
    """

    def __init__(
        self, *args: Any, tags: list[Any] | None = None, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.tags = tags or []
