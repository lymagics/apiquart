from hamcrest import assert_that, contains_exactly, equal_to, has_entries

from apiquart.security import iter_security_schemes, security_requirement
from tests.fakes import FakeApiKeyAuth, FakeBasicAuth, FakeBearerAuth, FakeMultiAuth


def test_describes_basic_auth_as_http_basic():
    _, scheme = next(iter_security_schemes(FakeBasicAuth()))
    assert_that(
        scheme,
        has_entries(type="http", scheme="basic"),
        "basic auth should map to the http/basic scheme",
    )


def test_describes_a_bearer_token_as_http_bearer():
    name, scheme = next(iter_security_schemes(FakeBearerAuth()))
    assert_that(
        (name, scheme["scheme"]),
        equal_to(("BearerAuth", "bearer")),
        "a bearer token should map to the http/bearer scheme",
    )


def test_describes_a_custom_header_as_an_api_key():
    _, scheme = next(iter_security_schemes(FakeApiKeyAuth()))
    assert_that(
        scheme,
        has_entries(type="apiKey", name="X-Gateway-Key"),
        "a custom header token should map to an apiKey scheme",
    )


def test_carries_the_auth_description_into_the_scheme():
    _, scheme = next(iter_security_schemes(FakeApiKeyAuth()))
    assert_that(
        scheme["description"],
        equal_to("Gateway issued key"),
        "the auth object's description should appear in the scheme",
    )


def test_emits_one_requirement_per_member_of_a_multi_auth():
    auth = FakeMultiAuth(FakeBasicAuth(), FakeBearerAuth())
    assert_that(
        security_requirement(auth),
        contains_exactly({"BasicAuth": []}, {"BearerAuth": []}),
        "a multi-auth should emit one alternative requirement per member",
    )
