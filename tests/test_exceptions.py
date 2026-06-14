from hamcrest import assert_that, calling, equal_to, has_entries, raises

from apiquart.exceptions import HTTPError, abort, build_envelope


def test_uses_the_status_phrase_as_the_default_message():
    error = HTTPError(503)
    assert_that(
        error.message,
        equal_to("Service Unavailable"),
        "default message should be the HTTP status phrase",
    )


def test_derives_the_machine_code_from_the_status():
    error = HTTPError(404)
    assert_that(
        error.code,
        equal_to("NOT_FOUND"),
        "machine code should be derived from the status name",
    )


def test_keeps_an_explicit_message():
    error = HTTPError(418, message="No coffee here")
    assert_that(
        error.message,
        equal_to("No coffee here"),
        "an explicit message must be preserved",
    )


def test_falls_back_to_a_generic_code_for_unknown_status():
    error = HTTPError(799)
    assert_that(
        error.code,
        equal_to("ERROR"),
        "an unknown status should fall back to a generic code",
    )


def test_raises_an_http_error_when_aborting():
    assert_that(
        calling(abort).with_args(429, "Slow down"),
        raises(HTTPError),
        "abort must raise an HTTPError",
    )


def test_nests_the_payload_under_an_error_key():
    envelope = build_envelope(HTTPError(400, "Bad data", detail={"field": "name"}))
    assert_that(
        envelope["error"],
        has_entries(code="BAD_REQUEST", message="Bad data", detail={"field": "name"}),
        "the envelope must nest code, message and detail under 'error'",
    )


def test_includes_the_request_id_when_present():
    envelope = build_envelope(HTTPError(500), request_id="req-9f2c")
    assert_that(
        envelope["error"]["requestId"],
        equal_to("req-9f2c"),
        "the envelope should carry the request id when one is supplied",
    )
