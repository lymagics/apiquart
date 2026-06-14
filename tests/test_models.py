from hamcrest import assert_that, equal_to, has_entries

from apiquart.models import BaseModel, CamelModel, EmptyModel


class _Widget(BaseModel):
    serial: int
    label: str


class _Profile(CamelModel):
    first_name: str
    last_name: str


def test_reads_attributes_from_an_orm_like_object():
    class Row:
        serial = 4071
        label = "left-handed"

    assert_that(
        _Widget.model_validate(Row()).serial,
        equal_to(4071),
        "BaseModel should read attributes off arbitrary objects",
    )


def test_emits_camel_case_keys_for_a_camel_model():
    profile = _Profile(first_name="Ada", last_name="Lovelace")
    assert_that(
        profile.model_dump(by_alias=True),
        has_entries(firstName="Ada", lastName="Lovelace"),
        "CamelModel should serialize keys in camelCase",
    )


def test_accepts_a_camel_case_alias_on_input():
    profile = _Profile.model_validate({"firstName": "Grace", "lastName": "Hopper"})
    assert_that(
        profile.last_name,
        equal_to("Hopper"),
        "a camelCase alias must be accepted on input",
    )


def test_has_no_fields_for_the_empty_model():
    assert_that(
        list(EmptyModel.model_fields),
        equal_to([]),
        "EmptyModel must declare no fields",
    )
