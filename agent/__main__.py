"""Test a site: `uv run -m agent snapshare`, or one page: `uv run -m agent snapshare /about`."""

import argparse
import asyncio
import json
import os
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

from agent import main
from agent.browser import DEVICES, Session
from agent.report import render

ROOT = Path(__file__).parent.parent


def load_site(name: str) -> dict:
    """Read sites/<name>.json, or a config file at the path given."""
    path = Path(name) if name.endswith(".json") else ROOT / "data" / "sites" / f"{name}.json"
    return json.loads(path.read_text())


def pages(site: dict, only: str | None) -> tuple[list[dict], list[str]]:
    """The site's pages to test, and the ones skipped, with why."""
    chosen, skipped = [], []
    for page in site["pages"]:
        if "env" in page:
            link = os.getenv(page["env"])
            if not link:
                skipped.append(f"{page['env']}: set it in .env to test this page")
                continue
            page = {**page, "path": link}
        if only is None or page["path"] == only:
            chosen.append(page)
    if only and not chosen:
        chosen.append({"path": only, "goal": "Work as a visitor would expect."})
    return chosen, skipped


async def test_site(
    site: dict, base_url: str, only: str | None, use_agent: bool, allow_writes: bool
) -> Path:
    started = datetime.now()
    slug = re.sub(r"[^a-z0-9]+", "-", site["name"].lower()).strip("-")
    out_dir = ROOT / "reports" / slug / f"{started:%Y-%m-%d_%H%M%S}"
    (out_dir / "screenshots").mkdir(parents=True)
    chosen, skipped = pages(site, only)
    summaries: dict[str, str] = {}
    async with async_playwright() as playwright:
        session = Session(playwright, base_url, out_dir, allow_writes)
        await session.start()
        try:
            for page in chosen:
                print(f"Testing {page['path']}")
                for device in DEVICES:
                    await session.open(page["path"], device)
                if use_agent:
                    summaries[page["path"]] = await main.run(
                        site, page["path"], page["goal"], session
                    )
        finally:
            await session.close()
    report = out_dir / "report.md"
    report.write_text(render(site["name"], session.findings, base_url, started, summaries, skipped))
    run = {
        "site": site["name"],
        "url": base_url,
        "started": started.isoformat(timespec="seconds"),
        "summaries": summaries,
        "skipped": skipped,
        "findings": [asdict(f) for f in session.findings],
        "screenshots": sorted(p.name for p in (out_dir / "screenshots").glob("*.png")),
    }
    (out_dir / "report.json").write_text(json.dumps(run, indent=2))
    return report


def cli() -> None:
    parser = argparse.ArgumentParser(description="Test a website's UI in a real browser.")
    parser.add_argument("site", help="a config in data/sites/, such as snapshare, or a path to one")
    parser.add_argument("page", nargs="?", help="one page to test, such as /about")
    parser.add_argument("--url", help="test another address, such as http://localhost:3000")
    parser.add_argument("--checks-only", action="store_true", help="skip the AI agent")
    parser.add_argument("--allow-writes", action="store_true", help="let forms really submit")
    args = parser.parse_args()
    site = load_site(args.site)
    url = args.url or site["url"]
    report = asyncio.run(test_site(site, url, args.page, not args.checks_only, args.allow_writes))
    print(f"Report: {report}")


if __name__ == "__main__":
    cli()
