import asyncio
import json
import socket
import threading
import time
import urllib.request

import pytest
from hamcrest import assert_that, equal_to
from hypercorn.asyncio import serve
from hypercorn.config import Config

from apiquart import APIQuart, BaseModel


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _wait_until_listening(port, deadline):
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.05)
    return False


@pytest.mark.deep
def test_serves_a_live_round_trip_over_a_real_asgi_server():
    port = _free_port()
    app = APIQuart(__name__, title="Deep API", version="9.9.9")

    class Pong(BaseModel):
        pong: int

    @app.get("/ping/<int:n>")
    @app.output(Pong)
    async def ping(n):
        return {"pong": n}

    stop = threading.Event()

    async def _run():
        config = Config()
        config.bind = [f"127.0.0.1:{port}"]

        async def _shutdown():
            await asyncio.get_event_loop().run_in_executor(None, stop.wait)

        await serve(app, config, shutdown_trigger=_shutdown)

    server = threading.Thread(target=lambda: asyncio.run(_run()), daemon=True)
    server.start()
    try:
        _wait_until_listening(port, time.monotonic() + 5)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/ping/77") as response:
            body = json.loads(response.read().decode())
    finally:
        stop.set()
        server.join(timeout=5)

    assert_that(
        body,
        equal_to({"pong": 77}),
        "the app should round-trip a request over a real ASGI server",
    )
