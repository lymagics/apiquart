from typing import Optional

from hamcrest import assert_that, equal_to
from pydantic import Field

from apiquart import APIQuart, BaseModel, FileField


async def test_injects_the_validated_json_body_as_a_keyword():
    app = APIQuart(__name__)

    class Order(BaseModel):
        sku: str
        qty: int

    @app.post("/orders")
    @app.input(Order, arg_name="order")
    async def place(order):
        return {"echo": order.sku}

    response = await app.test_client().post("/orders", json={"sku": "Z9", "qty": 3})
    assert_that(
        await response.get_json(),
        equal_to({"echo": "Z9"}),
        "the validated body should be injected under the chosen argument name",
    )


async def test_names_the_argument_after_the_location_by_default():
    app = APIQuart(__name__)

    class Filter(BaseModel):
        term: str = "none"

    @app.get("/find")
    @app.input(Filter, location="query")
    async def find(query_data):
        return {"term": query_data.term}

    response = await app.test_client().get("/find?term=otters")
    assert_that(
        await response.get_json(),
        equal_to({"term": "otters"}),
        "a query input should arrive as 'query_data'",
    )


async def test_collapses_repeated_query_values_into_a_list():
    app = APIQuart(__name__)

    class Tags(BaseModel):
        tag: list[str] = []

    @app.get("/items")
    @app.input(Tags, location="query")
    async def items(query_data):
        return {"tags": query_data.tag}

    response = await app.test_client().get("/items?tag=red&tag=blue&tag=green")
    assert_that(
        await response.get_json(),
        equal_to({"tags": ["red", "blue", "green"]}),
        "repeated query keys should collapse to a list for sequence fields",
    )


async def test_keeps_the_last_value_for_a_scalar_query_field():
    app = APIQuart(__name__)

    class Limit(BaseModel):
        limit: int = 0

    @app.get("/scan")
    @app.input(Limit, location="query")
    async def scan(query_data):
        return {"limit": query_data.limit}

    response = await app.test_client().get("/scan?limit=2&limit=8")
    assert_that(
        await response.get_json(),
        equal_to({"limit": 8}),
        "a scalar field should keep the last repeated value",
    )


async def test_rejects_invalid_input_with_a_validation_error():
    app = APIQuart(__name__)

    class Signup(BaseModel):
        email: str

    @app.post("/signup")
    @app.input(Signup)
    async def signup(json_data):
        return {"ok": True}

    response = await app.test_client().post("/signup", json={})
    assert_that(
        (response.status_code, (await response.get_json())["error"]["code"]),
        equal_to((422, "VALIDATION_ERROR")),
        "missing required input must yield a 422 validation error",
    )


async def test_reads_a_form_field():
    app = APIQuart(__name__)

    class LoginForm(BaseModel):
        username: str

    @app.post("/login")
    @app.input(LoginForm, location="form")
    async def login(form_data):
        return {"username": form_data.username}

    response = await app.test_client().post("/login", form={"username": "minerva"})
    assert_that(
        await response.get_json(),
        equal_to({"username": "minerva"}),
        "a form input should be read from the request body",
    )


async def test_reads_a_header_field_by_alias():
    app = APIQuart(__name__)

    class Headers(BaseModel):
        token: str = Field(alias="X-Token")

    @app.get("/gate")
    @app.input(Headers, location="headers")
    async def gate(headers_data):
        return {"token": headers_data.token}

    response = await app.test_client().get("/gate", headers={"X-Token": "sesame"})
    assert_that(
        await response.get_json(),
        equal_to({"token": "sesame"}),
        "a headers input should be read from the request headers",
    )


async def test_reads_a_cookie_field():
    app = APIQuart(__name__)

    class Session(BaseModel):
        sid: str

    @app.get("/whoami")
    @app.input(Session, location="cookies")
    async def whoami(cookies_data):
        return {"sid": cookies_data.sid}

    response = await app.test_client().get("/whoami", headers={"Cookie": "sid=c0ffee"})
    assert_that(
        await response.get_json(),
        equal_to({"sid": "c0ffee"}),
        "a cookies input should be read from the request cookies",
    )


async def test_reads_a_path_field():
    app = APIQuart(__name__)

    class PathArgs(BaseModel):
        year: int

    @app.get("/archive/<int:year>")
    @app.input(PathArgs, location="path")
    async def archive(year, path_data):
        return {"year": path_data.year}

    response = await app.test_client().get("/archive/1834")
    assert_that(
        await response.get_json(),
        equal_to({"year": 1834}),
        "a path input should be read from the matched route values",
    )


async def test_reads_an_optional_list_query_field():
    app = APIQuart(__name__)

    class OptTags(BaseModel):
        labels: Optional[list[str]] = None

    @app.get("/opt")
    @app.input(OptTags, location="query")
    async def opt(query_data):
        return {"labels": query_data.labels}

    response = await app.test_client().get("/opt?labels=x&labels=y")
    assert_that(
        await response.get_json(),
        equal_to({"labels": ["x", "y"]}),
        "an Optional[list] field should still collapse repeated values to a list",
    )


async def test_merges_form_fields_and_uploaded_files():
    from io import BytesIO

    from werkzeug.datastructures import FileStorage

    app = APIQuart(__name__)

    class Submission(BaseModel):
        caption: str
        attachment: Optional[FileField] = None

    @app.post("/submit")
    @app.input(Submission, location="form_and_files")
    async def submit(form_and_files_data):
        return {"caption": form_and_files_data.caption}

    upload = FileStorage(stream=BytesIO(b"bytes"), filename="note.txt")
    response = await app.test_client().post(
        "/submit",
        form={"caption": "sunset"},
        files={"attachment": upload},
    )
    assert_that(
        await response.get_json(),
        equal_to({"caption": "sunset"}),
        "form_and_files should merge form fields with uploaded files",
    )
