from hamcrest import assert_that, equal_to, has_key

from apiquart import APIQuart, BaseModel


def _token_auth():
    from quart_httpauth import HTTPTokenAuth

    auth = HTTPTokenAuth(scheme="Bearer")
    issued = {"golden-ticket": "charlie"}

    @auth.verify_token
    async def verify_token(token):
        return issued.get(token)

    return auth


async def test_rejects_a_request_without_credentials():
    app = APIQuart(__name__)
    auth = _token_auth()

    class Who(BaseModel):
        user: str

    @app.get("/whoami")
    @app.auth_required(auth)
    @app.output(Who)
    async def whoami():
        return {"user": auth.current_user()}

    response = await app.test_client().get("/whoami")
    assert_that(
        response.status_code,
        equal_to(401),
        "a protected route must reject anonymous requests",
    )


async def test_allows_a_request_with_a_valid_token():
    app = APIQuart(__name__)
    auth = _token_auth()

    class Who(BaseModel):
        user: str

    @app.get("/whoami")
    @app.auth_required(auth)
    @app.output(Who)
    async def whoami():
        return {"user": auth.current_user()}

    response = await app.test_client().get(
        "/whoami", headers={"Authorization": "Bearer golden-ticket"}
    )
    assert_that(
        await response.get_json(),
        equal_to({"user": "charlie"}),
        "a valid token should grant access and expose the current user",
    )


async def test_registers_the_security_scheme_in_the_spec():
    app = APIQuart(__name__)
    auth = _token_auth()

    class Who(BaseModel):
        user: str

    @app.get("/whoami")
    @app.auth_required(auth)
    @app.output(Who)
    async def whoami():
        return {"user": auth.current_user()}

    assert_that(
        app.spec["components"]["securitySchemes"],
        has_key("BearerAuth"),
        "auth_required should register the matching security scheme",
    )
