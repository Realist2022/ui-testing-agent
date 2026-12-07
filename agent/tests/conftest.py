import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from agent.browser import Session

SITE = Path(__file__).parents[2] / "data" / "evals" / "site"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="session")
def site_url():
    """Serve the test site, which has problems planted in it."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=SITE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
async def session(site_url, tmp_path):
    (tmp_path / "screenshots").mkdir()
    async with async_playwright() as playwright:
        s = Session(playwright, site_url, tmp_path)
        await s.start()
        yield s
        await s.close()
