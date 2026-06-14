from typing import Optional

from hamcrest import (
    assert_that,
    contains_string,
    equal_to,
    has_entries,
    has_item,
    has_key,
    is_not,
    starts_with,
)

from apiquart import APIQuart, BaseModel


def test_defaults_to_openapi_3_1():
    app = APIQuart(__name__)
    assert_that(
        app.spec["openapi"],
        starts_with("3.1"),
        "the default OpenAPI version should be 3.1.x",
    )


def test_types_an_integer_path_parameter():
    app = APIQuart(__name__)

    class Thing(BaseModel):
        id: int

    @app.get("/things/<int:thing_id>")
    @app.output(Thing)
    async def get_thing(thing_id):
        return {"id": thing_id}

    parameter = app.spec["paths"]["/things/{thing_id}"]["get"]["parameters"][0]
    assert_that(
        parameter,
        has_entries(name="thing_id", **{"in": "path"}, schema={"type": "integer"}),
        "an <int:...> converter should become an integer path parameter",
    )


def test_turns_query_model_fields_into_parameters():
    app = APIQuart(__name__)

    class Search(BaseModel):
        q: str

    @app.get("/search")
    @app.input(Search, location="query")
    async def search(query_data):
        return {}

    names = [p["name"] for p in app.spec["paths"]["/search"]["get"]["parameters"]]
    assert_that(
        names,
        has_item("q"),
        "each query model field should become a parameter",
    )


def test_references_the_output_model_in_the_response():
    app = APIQuart(__name__)

    class Book(BaseModel):
        title: str

    @app.get("/book")
    @app.output(Book)
    async def book():
        return {"title": "Dune"}

    schema = app.spec["paths"]["/book"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    assert_that(
        schema["$ref"],
        equal_to("#/components/schemas/Book"),
        "the response should reference the output model in components",
    )


def test_hides_an_endpoint_marked_hidden():
    app = APIQuart(__name__)

    @app.get("/secret")
    @app.doc(hide=True)
    async def secret():
        return {}

    assert_that(
        app.spec["paths"],
        is_not(has_key("/secret")),
        "an endpoint marked hide=True must not appear in the spec",
    )


def test_documents_the_auto_validation_error_response():
    app = APIQuart(__name__)

    class Payload(BaseModel):
        name: str

    @app.post("/things")
    @app.input(Payload)
    async def create(json_data):
        return {}

    assert_that(
        app.spec["paths"]["/things"]["post"]["responses"],
        has_key("422"),
        "an @input route should auto-document the 422 response",
    )


def test_runs_a_registered_spec_processor():
    app = APIQuart(__name__)

    @app.spec_processor
    def stamp(spec):
        spec["info"]["x-team"] = "platform"
        return spec

    assert_that(
        app.spec["info"],
        has_entries(**{"x-team": "platform"}),
        "a registered spec processor should be able to mutate the spec",
    )


async def test_renders_the_spec_endpoint_as_json():
    app = APIQuart(__name__)
    response = await app.test_client().get("/openapi.json")
    assert_that(
        (await response.get_json())["openapi"],
        contains_string("3.1"),
        "the spec endpoint should serve the generated document",
    )


def test_documents_a_form_body_as_multipart():
    app = APIQuart(__name__)

    class Upload(BaseModel):
        title: str

    @app.post("/upload")
    @app.input(Upload, location="form")
    async def upload(form_data):
        return {}

    assert_that(
        app.spec["paths"]["/upload"]["post"]["requestBody"]["content"],
        has_key("multipart/form-data"),
        "a form input should be documented as a multipart request body",
    )


def test_down_converts_nullable_for_openapi_3_0():
    app = APIQuart(__name__)
    app.config["OPENAPI_VERSION"] = "3.0.3"

    class Memo(BaseModel):
        note: Optional[str] = None

    @app.get("/memo")
    @app.output(Memo)
    async def memo():
        return {}

    assert_that(
        app.spec["components"]["schemas"]["Memo"]["properties"]["note"],
        has_entries(nullable=True),
        "an Optional field should down-convert to nullable for 3.0",
    )


async def test_serves_yaml_when_configured():
    app = APIQuart(__name__)
    app.config["SPEC_FORMAT"] = "yaml"
    response = await app.test_client().get("/openapi.json")
    assert_that(
        response.headers["content-type"],
        contains_string("yaml"),
        "the spec endpoint should serve YAML when SPEC_FORMAT is yaml",
    )


def test_applies_doc_metadata_to_the_operation():
    app = APIQuart(__name__)

    @app.get("/widgets")
    @app.doc(
        summary="List widgets",
        tags=["widgets"],
        deprecated=True,
        operation_id="widgets_list",
        external_docs={"url": "https://example.test/widgets"},
    )
    async def widgets():
        return {}

    assert_that(
        app.spec["paths"]["/widgets"]["get"],
        has_entries(
            summary="List widgets",
            operationId="widgets_list",
            deprecated=True,
            tags=["widgets"],
        ),
        "@doc metadata should flow onto the operation",
    )


def test_documents_an_empty_response_without_content():
    from apiquart import EmptyModel

    app = APIQuart(__name__)

    @app.delete("/sessions/<int:sid>")
    @app.output(EmptyModel, status_code=204)
    async def drop(sid):
        return ""

    assert_that(
        app.spec["paths"]["/sessions/{sid}"]["delete"]["responses"]["204"],
        is_not(has_key("content")),
        "a 204 EmptyModel response should be documented without a body",
    )
