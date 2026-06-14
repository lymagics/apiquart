from hamcrest import assert_that, contains_inanyorder, equal_to
from quart.views import MethodView

from apiquart import APIQuart, BaseModel


def _app_with_view():
    app = APIQuart(__name__)

    class Gadget(BaseModel):
        id: int

    class GadgetIn(BaseModel):
        name: str

    class GadgetAPI(MethodView):
        @app.output(Gadget)
        async def get(self, gadget_id):
            return {"id": gadget_id}

        @app.input(GadgetIn)
        @app.output(Gadget, status_code=201)
        async def post(self, gadget_id, json_data):
            return {"id": gadget_id}

    app.add_url_rule("/gadgets/<int:gadget_id>", view_func=GadgetAPI.as_view("gadget"))
    return app


async def test_dispatches_a_methodview_get():
    app = _app_with_view()
    response = await app.test_client().get("/gadgets/31")
    assert_that(
        await response.get_json(),
        equal_to({"id": 31}),
        "a MethodView GET should be parsed and serialized",
    )


def test_documents_every_methodview_verb():
    app = _app_with_view()
    assert_that(
        list(app.spec["paths"]["/gadgets/{gadget_id}"]),
        contains_inanyorder("get", "post"),
        "each HTTP verb on a MethodView should appear in the spec",
    )
