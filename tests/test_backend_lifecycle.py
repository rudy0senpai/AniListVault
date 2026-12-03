"""Backend startup/shutdown lifecycle tests.

These verify the FastAPI backend starts, serves requests, and shuts down
cleanly (without touching the user's database file).
"""

from __future__ import annotations

import socket
import threading
import time

from httpx import get
from uvicorn import Config, Server

from backend.main import create_app


def _start_server(port: int):
    """Start the backend on a given port; return (server, thread)."""
    app = create_app()
    config = Config(
        app=app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        use_colors=False,
        backlog=1,
    )
    server = Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(60):
        if not thread.is_alive():
            break
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return server, thread
        except OSError:
            time.sleep(0.1)

    raise AssertionError("backend did not start listening")


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_backend_starts_and_responds(isolated_database):
    """Backend lifecycle uses an isolated temporary database, never user data."""
    assert isolated_database.is_file()

    port = _free_port()
    server, thread = _start_server(port)

    try:
        resp = get(f"http://127.0.0.1:{port}/api/health", timeout=5)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

        summary = get(f"http://127.0.0.1:{port}/api/library/summary", timeout=5)
        assert summary.status_code == 200
        assert summary.json()["anime"]["total"] == 0
        assert summary.json()["literature"]["total"] == 0
    finally:
        server.should_exit = True
        thread.join(timeout=5)

    assert not thread.is_alive(), "server thread did not exit on shutdown"


def test_backend_shuts_down_when_exited():
    port = _free_port()
    server, thread = _start_server(port)
    assert thread.is_alive()
    server.should_exit = True
    thread.join(timeout=5)
    assert not thread.is_alive(), "server did not shut down"
