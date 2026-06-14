from typing import Optional

from hamcrest import assert_that, equal_to, is_

from apiquart import APIQuart, BaseModel, EmptyModel


async def test_serializes_the_return_value_through_the_model():
    app = APIQuart(__name__)

    class Coord(BaseModel):
        lat: float
        lon: float

    @app.get("/here")
    @app.output(Coord)
    async def here():
        return {"lat": 51.5, "lon": -0.12, "extra": "dropped"}

    response = await app.test_client().get("/here")
    assert_that(
        await response.get_json(),
        equal_to({"lat": 51.5, "lon": -0.12}),
        "output should serialize only the model's declared fields",
    )


async def test_applies_the_declared_status_code():
    app = APIQuart(__name__)

    class Created(BaseModel):
        id: int

    @app.post("/make")
    @app.output(Created, status_code=201)
    async def make():
        return {"id": 88}

    response = await app.test_client().post("/make")
    assert_that(
        response.status_code,
        equal_to(201),
        "the declared status code should be applied",
    )


async def test_lets_a_tuple_override_the_status_code():
    app = APIQuart(__name__)

    class Note(BaseModel):
        text: str

    @app.get("/note")
    @app.output(Note, status_code=200)
    async def note():
        return {"text": "accepted"}, 202

    response = await app.test_client().get("/note")
    assert_that(
        response.status_code,
        equal_to(202),
        "a returned tuple should override the default status code",
    )


async def test_returns_an_empty_body_for_the_empty_model():
    app = APIQuart(__name__)

    @app.delete("/gone/<int:n>")
    @app.output(EmptyModel, status_code=204)
    async def gone(n):
        return ""

    response = await app.test_client().delete("/gone/5")
    assert_that(
        (response.status_code, (await response.get_data()).decode()),
        equal_to((204, "")),
        "an EmptyModel output should produce an empty 204 body",
    )


async def test_drops_none_values_when_exclude_none_is_set():
    app = APIQuart(__name__)

    class Maybe(BaseModel):
        name: str
        nickname: Optional[str] = None

    @app.get("/maybe")
    @app.output(Maybe, exclude_none=True)
    async def maybe():
        return {"name": "Quentin"}

    response = await app.test_client().get("/maybe")
    assert_that(
        "nickname" in (await response.get_json()),
        is_(False),
        "exclude_none should omit null fields from the response",
    )
