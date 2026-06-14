from hamcrest import assert_that, equal_to, has_item

from apiquart import APIBlueprint, APIQuart, BaseModel


def _app_with_blueprint():
    app = APIQuart(__name__)
    bp = APIBlueprint("zoo", __name__, tags=["zoo"])

    class Animal(BaseModel):
        species: str

    @bp.get("/animals/<int:animal_id>")
    @bp.output(Animal)
    async def animal(animal_id):
        return {"species": "okapi"}

    app.register_blueprint(bp)
    return app


async def test_serves_a_blueprint_route():
    app = _app_with_blueprint()
    response = await app.test_client().get("/animals/12")
    assert_that(
        await response.get_json(),
        equal_to({"species": "okapi"}),
        "a blueprint route should serve and serialize like an app route",
    )


def test_applies_the_blueprint_tags_to_the_operation():
    app = _app_with_blueprint()
    assert_that(
        app.spec["paths"]["/animals/{animal_id}"]["get"]["tags"],
        has_item("zoo"),
        "blueprint tags should default the operation tags",
    )
