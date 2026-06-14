from hamcrest import assert_that, contains_string, equal_to

from apiquart import APIQuart
from apiquart.ui import resolve_ui


def test_defaults_to_swagger_ui():
    app = APIQuart(__name__)
    assert_that(
        resolve_ui(app, None),
        equal_to("swagger_ui"),
        "the default docs UI should be swagger_ui",
    )


def test_honours_a_switchable_ui_override():
    app = APIQuart(__name__, docs_ui="swagger_ui")
    assert_that(
        resolve_ui(app, "redoc"),
        equal_to("redoc"),
        "a ?ui override should win when switching is enabled",
    )


def test_ignores_an_unknown_ui_request():
    app = APIQuart(__name__, docs_ui="rapidoc")
    assert_that(
        resolve_ui(app, "hologram"),
        equal_to("rapidoc"),
        "an unknown UI request should fall back to the configured UI",
    )


def test_refuses_to_switch_when_switching_is_disabled():
    app = APIQuart(__name__, docs_ui="elements")
    app.config["DOCS_UI_SWITCHABLE"] = False
    assert_that(
        resolve_ui(app, "redoc"),
        equal_to("elements"),
        "a ?ui override must be ignored when switching is disabled",
    )


async def test_renders_the_selected_ui_template():
    app = APIQuart(__name__, docs_ui="redoc")
    response = await app.test_client().get("/docs")
    assert_that(
        (await response.get_data()).decode(),
        contains_string("redoc"),
        "the docs endpoint should render the selected UI's template",
    )
