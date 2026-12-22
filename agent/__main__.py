"""Test a site: `uv run -m agent snapshare`, or one page: `uv run -m agent snapshare /about`."""

import argparse
import asyncio
import json
import os
import re
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from langgraph.errors import GraphRecursionError
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

from agent import labels as labelled
from agent import main
from agent.browser import DEVICES, ENGINES, Session
from agent.privacy import sanitize_url
from agent.report import LABELS, Finding, Label, Usage, render

ROOT = Path(__file__).parent.parent
SITES = ROOT / "data" / "sites"


def host(url: str) -> str:
    """The address without www., so www.example.com and example.com are one site."""
    return urlparse(url).netloc.lower().removeprefix("www.")


def load_site(name: str) -> dict:
    """Read data/sites/<name>.json or a config file at the path given. For a URL, use the
    config with the same address if there is one, or else test its home page."""
    if re.match(r"https?://", name):
        url = name.rstrip("/")
        for path in sorted(SITES.glob("*.json")):
            site = json.loads(path.read_text())
            if host(site["url"]) == host(url):
                return {**site, "url": url}
        return {
            "name": host(url),
            "url": url,
            "about": "",
            "pages": [{"path": "/", "goal": "Work as a visitor would expect."}],
        }
    path = Path(name) if name.endswith(".json") else SITES / f"{name}.json"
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


def reports_dir() -> Path:
    return Path(os.getenv("REPORTS_DIR", ROOT / "reports"))


def first_line(error: Exception) -> str:
    return str(error).strip().splitlines()[0]


async def test_site(
    site: dict,
    base_url: str,
    only: str | None,
    use_agent: bool,
    allow_writes: bool,
    browsers: tuple[str, ...] = ("chromium",),
    labels: list[Label] | None = None,
) -> Path:
    """Test the site in each browser. The AI pass and the labelled buttons run in the first
    browser only, to keep the cost down. A browser that fails is noted in the report and the others carry on."""
    started = datetime.now()
    clock = time.monotonic()
    slug = re.sub(r"[^a-z0-9]+", "-", site["name"].lower()).strip("-")
    out_dir = reports_dir() / slug / f"{started:%Y-%m-%d_%H%M%S}"
    (out_dir / "screenshots").mkdir(parents=True)
    chosen, skipped = pages(site, only)
    summaries: dict[str, str] = {}
    findings: list[Finding] = []
    errors: list[str] = []
    usage = Usage()
    label_results: list[dict[str, str]] = []
    async with async_playwright() as playwright:
        for engine in browsers:
            session = Session(playwright, base_url, out_dir, allow_writes, engine)
            try:
                await session.start()
            except PlaywrightError as e:
                errors.append(f"{engine}: couldn't start ({first_line(e)})")
                continue
            try:
                for page in chosen:
                    shown = sanitize_url(page["path"])
                    print(f"Testing {shown} in {engine}")
                    try:
                        for device in DEVICES:
                            await session.open(page["path"], device)
                        if use_agent and engine == browsers[0]:
                            summaries[shown] = await main.run(
                                site, page["path"], page["goal"], session, usage=usage
                            )
                    except PlaywrightError as e:
                        errors.append(sanitize_url(f"{shown} in {engine}: {first_line(e)}"))
                    except GraphRecursionError:
                        errors.append(f"{shown} in {engine}: the AI ran out of steps")
                for label in (labels or []) if engine == browsers[0] else []:
                    print(f"Testing a labelled {label.kind} in {engine}")
                    llm = main.model() if use_agent else None
                    try:
                        label_results.append(await labelled.check(label, session, llm, usage))
                    except PlaywrightError as e:
                        errors.append(sanitize_url(f'"{label.name}" in {engine}: {first_line(e)}'))
            finally:
                await session.close()
            findings += session.findings
    seconds = round(time.monotonic() - clock, 1)
    report = out_dir / "report.md"
    report.write_text(
        render(
            site["name"],
            findings,
            sanitize_url(base_url),
            started,
            summaries,
            skipped,
            errors,
            seconds,
            usage,
            label_results,
        ),
        encoding="utf-8",
    )
    run = {
        "site": site["name"],
        "url": sanitize_url(base_url),
        "started": started.isoformat(timespec="seconds"),
        "browsers": list(browsers),
        "duration_seconds": seconds,
        "tokens": {"input": usage.input_tokens, "output": usage.output_tokens},
        "estimated_cost_usd": round(usage.cost_usd, 6),
        "summaries": summaries,
        "labels": label_results,
        "skipped": skipped,
        "errors": errors,
        "findings": [{"id": f.id, **asdict(f)} for f in findings],
        "dismissed_finding_ids": [],
        "screenshots": sorted(p.name for p in (out_dir / "screenshots").glob("*.png")),
    }
    (out_dir / "report.json").write_text(json.dumps(run, indent=2))
    return report


def cli() -> None:
    parser = argparse.ArgumentParser(description="Test a website's UI in a real browser.")
    parser.add_argument(
        "site", help="a config in data/sites/ such as snapshare, a path to one, or a URL"
    )
    parser.add_argument("page", nargs="?", help="one page to test, such as /about")
    parser.add_argument("--url", help="test another address, such as http://localhost:3000")
    parser.add_argument("--browser", choices=[*ENGINES, "all"], default="chromium")
    parser.add_argument("--checks-only", action="store_true", help="skip the AI agent")
    parser.add_argument("--allow-writes", action="store_true", help="let forms really submit")
    parser.add_argument(
        "--labels",
        type=LABELS.validate_json,
        help="buttons on the home page and what each should do, as JSON from the dashboard",
    )
    args = parser.parse_args()
    site = load_site(args.site)
    url = args.url or site["url"]
    browsers = ENGINES if args.browser == "all" else (args.browser,)
    report = asyncio.run(
        test_site(
            site, url, args.page, not args.checks_only, args.allow_writes, browsers, args.labels
        )
    )
    print(f"Report: {report}")


if __name__ == "__main__":
    cli()
