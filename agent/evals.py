"""Score the agent on the test site, whose planted issues are in evals/.

`uv run -m agent.evals` calls the model, so it costs a little each run.
"""

import asyncio
import json
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright

from agent import main
from agent.browser import Session
from agent.report import Finding

ROOT = Path(__file__).parent.parent
SITE = ROOT / "data" / "evals" / "site"
SITE_CONFIG = {
    "name": "SnapTest",
    "about": "A test site for sharing event photos.",
}
PAGES = {
    "/": "Explain the product and lead visitors to pricing and sign-up.",
    "/pricing.html": "Show the plans and their prices.",
}


def score(planted: list[dict], findings: list[Finding]) -> list[tuple[str, bool]]:
    """For each planted issue, whether any of the agent's findings mentions it."""
    texts = [f"{f.title} {f.detail}".lower() for f in findings if f.source == "agent"]
    return [
        (p["issue"], any(k.lower() in t for k in p["keywords"] for t in texts)) for p in planted
    ]


async def evaluate() -> list[tuple[str, bool]]:
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=SITE)
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out_dir = Path(tempfile.mkdtemp())
    (out_dir / "screenshots").mkdir()
    async with async_playwright() as playwright:
        session = Session(playwright, f"http://127.0.0.1:{server.server_port}", out_dir)
        await session.start()
        try:
            for path, goal in PAGES.items():
                await main.run(SITE_CONFIG, path, goal, session)
        finally:
            await session.close()
            server.shutdown()
    planted = json.loads((ROOT / "data" / "evals" / "planted_issues.json").read_text())
    return score(planted, session.findings)


if __name__ == "__main__":
    results = asyncio.run(evaluate())
    for issue, found in results:
        print(f"{'found ' if found else 'MISSED'}  {issue}")
    print(f"Score: {sum(found for _, found in results)}/{len(results)}")
