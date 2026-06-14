# Changelog

## 0.0.1

Initial release. A minimalistic API framework layered on
[Quart](https://github.com/pallets/quart) and [Pydantic v2](https://docs.pydantic.dev/).

- `APIQuart` — a thin `quart.Quart` subclass carrying the `input` / `output` /
  `doc` / `auth_required` decorators.
- `@app.input` — declarative request parsing and validation for the `json`,
  `query`, `form`, `files`, `form_and_files`, `headers`, `cookies` and `path`
  locations; the validated Pydantic model instance is injected as a keyword
  argument.
- `@app.output` — declarative response serialization from any ORM object, dict,
  or model instance via Pydantic.
- `@app.doc` — OpenAPI operation metadata (summary, description, tags, …).
- `@app.auth_required` — first-class authentication via
  [quart-httpauth](https://github.com/lymagics/quart-httpauth), with automatic
  security-scheme generation (Basic, Bearer, API-key).
- Automatic **OpenAPI 3.1** generation derived directly from the Pydantic models,
  served at `/openapi.json`, plus interactive docs at `/docs` rendered by any of
  four UIs (Swagger UI, Redoc, RapiDoc, Stoplight Elements).
- A consistent JSON error envelope with `abort()` / `HTTPError`, reshaping
  Quart's own `HTTPException`s into the same shape.
- `APIBlueprint`, `MethodView` support, and a `PaginationMeta` /
  `pagination_builder` helper.
- Every hook (validators, processors, auth callbacks) may be written as either
  `def` or `async def`.
