import json

import pytest
from langgraph.errors import GraphRecursionError

from agent import __main__ as cli
from agent import checks
from agent.browser import describe_change

PAGE = """
<div inert><button>Preview</button></div>
<button>Dead</button>
<button>Dead</button>
<button onclick="document.body.append('Bought')">Buy</button>
<button disabled>Off</button>
<button aria-current="true">Slide 1</button>
<a href="/pricing.html">Pricing</a>
<a href="#">Nowhere</a>
<form><input required><button>Send</button></form>
<input type="file" id="f" hidden><button onclick="f.click()">Upload</button>
<button onclick="alert('Hi')">Greet</button>
<button onclick="fetch('/x', {method: 'POST'}).catch(() => {})">Like</button>
<button onclick="fetch('/pricing.html')">Load</button>
<button onclick="document.documentElement.classList.toggle('dark')">Theme</button>
"""


@pytest.fixture
async def page(session, monkeypatch):
    """The test page in place of the site's home page, also when it's loaded again."""

    async def fulfill(route):
        await route.fulfill(body=PAGE, content_type="text/html")

    await session.load("/", "desktop")
    await session.page.route("**/", fulfill)
    await session.load("/", "desktop")
    return session


async def test_only_dead_buttons_are_found(page):
    page_map = await checks.dead_buttons(page)
    did = {(b["name"], b["nth"]): (b["status"], b["happened"]) for b in page_map["buttons"]}
    assert ("Preview", 0) not in did
    skipped = {key for key, (status, _) in did.items() if status == "skipped"}
    assert skipped == {("Dead", 1), ("Off", 0), ("Slide 1", 0), ("Pricing", 0)}
    dead = {key for key, (status, _) in did.items() if status == "dead"}
    assert dead == {("Dead", 0), ("Nowhere", 0)}
    assert "Bought" in did["Buy", 0][1]
    assert did["Send", 0][1] == "The browser asked for the form's missing fields."
    assert did["Upload", 0][1] == "It opened a file picker."
    assert did["Greet", 0][1] == 'It showed a message: "Hi".'
    assert "blocked it from sending data: POST" in did["Like", 0][1]
    assert did["Load", 0][1] == "It loaded data, but nothing on the page changed."
    assert [f.title for f in page.findings] == [
        '"Dead" does nothing when clicked',
        '"Nowhere" does nothing when clicked',
    ]
    finding = page.findings[1]
    assert (finding.severity, finding.source) == ("high", "check")
    assert finding.steps.endswith('2. Click the "Nowhere" link.')
    assert (page.out_dir / "screenshots" / page_map["picture"]).stat().st_size > 1000


async def test_a_moving_page_does_not_hide_a_dead_button(session):
    await session.load("/", "desktop")
    await session.page.set_content("""<button>Dead</button><p id="p"></p><script>
        document.querySelector("button").onclick = () =>
          setTimeout(() => { p.textContent += "slide"; }, 1000)</script>""")
    assert (await session.click_control("button", "Dead", 0)).dead


async def test_a_button_is_clicked_once_per_run(session):
    await session.load("/", "phone")
    first = await checks.dead_buttons(session)
    await session.load("/", "phone")
    again = await checks.dead_buttons(session)
    statuses = [
        next(b["status"] for b in m["buttons"] if b["name"] == "Download all")
        for m in (first, again)
    ]
    assert statuses == ["dead", "skipped"]
    assert all(b["x"] >= 0 and b["x"] + b["w"] <= 100.1 for b in first["buttons"])
    assert all(b["y"] >= 0 and b["y"] + b["h"] <= 100.1 for b in first["buttons"])


def test_describe_change():
    before = {"url": "http://x/", "heading": "", "lines": ["a"], "html": "a", "y": 0}
    assert describe_change(before, {**before, "url": "http://x/#"}) == []
    assert describe_change(before, {**before, "html": "b", "y": 400}) == [
        "Something on the page changed, but no new text appeared.",
        "The page scrolled.",
    ]
    assert describe_change(before, {**before, "lines": ["a", "a", "Log in"]}) == [
        'New text appeared: "a", "Log in".'
    ]


async def test_a_run_saves_its_buttons(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))

    async def out_of_steps(*args, **kwargs):
        raise GraphRecursionError("limit")

    monkeypatch.setattr(cli.main, "run", out_of_steps)
    site = {**cli.load_site(site_url), "name": "Snap → Test"}
    report = await cli.test_site(site, site_url, None, True, False)
    assert "Snap → Test" in report.read_text(encoding="utf-8")
    run = json.loads((report.parent / "report.json").read_text())
    assert run["errors"] == ["/ in chromium: the AI ran out of steps"]
    assert [(m["page"], m["device"]) for m in run["buttons"]] == [("/", "desktop"), ("/", "phone")]
    assert set(run["buttons"][0]["buttons"][0]) == {
        "kind",
        "name",
        "nth",
        "x",
        "y",
        "w",
        "h",
        "status",
        "happened",
    }
    assert '"Download all" does nothing when clicked' in {f["title"] for f in run["findings"]}


async def test_nothing_is_clicked_when_writes_are_allowed(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    report = await cli.test_site(cli.load_site(site_url), site_url, None, False, True)
    assert json.loads((report.parent / "report.json").read_text())["buttons"] == []
