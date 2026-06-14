apiquart
========

``apiquart`` is the minimalistic API framework for
`Quart <https://github.com/pallets/quart>`_. It brings
`APIFlask <https://apiflask.com/>`_-style ergonomics to Quart's async-native
world by layering declarative request/response validation and automatic
**OpenAPI 3.1** documentation on top of `Pydantic v2
<https://docs.pydantic.dev/>`_.

It is intentionally thin: an :class:`apiquart.APIQuart` app is a
``quart.Quart`` subclass, your schemas are plain Pydantic models, and removing
every decorator still leaves a working route. Every hook — validators,
processors, and authentication callbacks — may be written as either ``def`` or
``async def``.

Installation
------------

.. code-block:: text

    uv pip install apiquart

The distribution name is ``apiquart``; the import name is ``apiquart``. Optional
extras: ``apiquart[auth]`` for authentication and ``apiquart[yaml]`` for YAML
spec output.

Quickstart
----------

.. code-block:: python

    from apiquart import APIQuart, BaseModel, abort

    app = APIQuart(__name__, title="Pets API", version="1.0.0")

    class PetIn(BaseModel):
        name: str
        category: str = "other"

    class PetOut(PetIn):
        id: int

    pets: dict[int, dict] = {}

    @app.post("/pets")
    @app.input(PetIn, arg_name="pet")
    @app.output(PetOut, status_code=201)
    async def create_pet(pet):
        pet_id = len(pets) + 1
        pets[pet_id] = {"id": pet_id, **pet.model_dump()}
        return pets[pet_id]

The OpenAPI spec is served at ``/openapi.json`` and the interactive docs at
``/docs``.

Input
-----

.. code-block:: python

    @app.input(model, location="json", arg_name=None)

``location`` is one of ``json``, ``query``, ``form``, ``files``,
``form_and_files``, ``headers``, ``cookies`` or ``path``. The validated model
instance is injected as ``f"{location}_data"`` unless ``arg_name`` is given.
Multiple ``@app.input`` decorators stack for different locations. Invalid input
raises ``422`` with the standard error envelope.

Output
------

.. code-block:: python

    @app.output(model, status_code=200)

The handler's return value is validated and serialized with
``model.model_validate(obj).model_dump(mode="json")``. Handlers may return
``obj``, ``(obj, status)`` or ``(obj, status, headers)``. Use ``EmptyModel`` with
``status_code=204`` to document an empty response.

Errors
------

.. code-block:: python

    from apiquart import abort, HTTPError

    abort(404, message="Pet not found", detail={"id": pet_id})

Every error is rendered as a single JSON envelope. Quart's own
``HTTPException`` instances are reshaped into the same format. The envelope shape
is overridable with ``@app.error_processor``.

Authentication
--------------

.. code-block:: python

    from quart_httpauth import HTTPTokenAuth

    auth = HTTPTokenAuth(scheme="Bearer")

    @auth.verify_token
    async def verify_token(token):
        return lookup_user(token)

    @app.get("/admin/stats")
    @app.auth_required(auth, roles="admin")
    async def stats():
        return {"user": auth.current_user()}

apiquart introspects the auth object and registers the matching OpenAPI security
scheme: Basic auth becomes ``http/basic``, a Bearer token becomes
``http/bearer``, and a custom-header token becomes ``apiKey``.

Interactive docs
----------------

``/docs`` renders the spec with the UI selected by the ``docs_ui`` constructor
argument (``swagger_ui``, ``redoc``, ``rapidoc`` or ``elements``). Because all
four read the same ``/openapi.json``, a request may override the UI with
``?ui=<name>`` while ``DOCS_UI_SWITCHABLE`` is enabled.

Configuration
-------------

Configuration keys are set on ``app.config`` — for example ``DOCS_UI``,
``OPENAPI_VERSION``, ``SPEC_FORMAT``, ``VALIDATION_ERROR_STATUS_CODE`` and
``BASE_RESPONSE_MODEL``. See the design document for the full list.
