"""Fake auth objects used in place of mocks (per the testing rules)."""


class FakeBasicAuth:
    scheme = "Basic"
    header = None
    description = None


class FakeBearerAuth:
    scheme = "Bearer"
    header = None
    description = None


class FakeApiKeyAuth:
    scheme = "Bearer"
    header = "X-Gateway-Key"
    description = "Gateway issued key"


class FakeMultiAuth:
    def __init__(self, main, *additional):
        self.main_auth = main
        self.additional_auth = list(additional)
