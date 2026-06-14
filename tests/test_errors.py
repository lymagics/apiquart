from hamcrest import assert_that, equal_to, has_entries, has_key, is_not

from apiquart import APIQuart, abort


async def test_returns_the_envelope_for_an_abort():
    app = APIQuart(__name__)

    @app.get("/teapot")
    async def teapot():
        abort(418, message="I only brew tea")
        return {}

    response = await app.test_client().get("/teapot")
    assert_that(
        (await response.get_json())["error"],
        has_entries(code="IM_A_TEAPOT", message="I only brew tea"),
        "abort should produce the standard error envelope",
    )


async def test_sets_the_status_code_on_the_error_response():
    app = APIQuart(__name__)

    @app.get("/locked")
    async def locked():
        abort(423, message="Resource locked")
        return {}

    response = await app.test_client().get("/locked")
    assert_that(
        response.status_code,
        equal_to(423),
        "the response status code must match the raised error",
    )


async def test_reshapes_an_unknown_route_into_the_envelope():
    app = APIQuart(__name__)
    response = await app.test_client().get("/no-such-place")
    assert_that(
        (await response.get_json()),
        has_key("error"),
        "Quart's own 404 should be reshaped into the JSON envelope",
    )


async def test_lets_the_error_processor_rewrite_the_envelope():
    app = APIQuart(__name__)

    @app.error_processor
    def flatten(envelope, error):
        return {"failure": error.code}

    @app.get("/boom")
    async def boom():
        abort(400, message="nope")
        return {}

    response = await app.test_client().get("/boom")
    assert_that(
        await response.get_json(),
        equal_to({"failure": "BAD_REQUEST"}),
        "a registered error processor should be able to replace the envelope",
    )


async def test_omits_detail_when_none_was_supplied():
    app = APIQuart(__name__)

    @app.get("/plain")
    async def plain():
        abort(409, message="conflict")
        return {}

    response = await app.test_client().get("/plain")
    assert_that(
        (await response.get_json())["error"],
        is_not(has_key("detail")),
        "the envelope should omit detail when none was provided",
    )
