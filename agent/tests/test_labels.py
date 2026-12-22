import json
from typing import Literal

import pytest
from langchain_core.messages import AIMessage
from langgraph.errors import GraphRecursionError
from pydantic import ValidationError

from agent import __main__ as cli
from agent import labels
from agent.browser import describe_change
from agent.report import LABELS, Label, Usage
from agent.tests.test_agent import USAGE, StubModel


def label(
    name,
    expected,
    kind: Literal["button", "link"] = "button",
    device: Literal["desktop", "phone"] = "desktop",
    nth=0,
):
    return Label(device=device, kind=kind, name=name, nth=nth, expected=expected)


def verdict(result, note="Because.", fix=""):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": "Verdict", "args": {"result": result, "note": note, "fix": fix}, "id": "1"}
        ],
        usage_metadata=USAGE,
        response_metadata={"token_usage": {"cost": 0.001}},
    )


def model(*replies):
    return StubModel(messages=iter(replies))


async def test_capture_lists_buttons_where_they_are(site_url, tmp_path):
    await labels.capture(site_url, tmp_path)
    page_map = json.loads((tmp_path / "page_map.json").read_text())
    assert set(page_map) == {"desktop", "phone"}
    for device, page in page_map.items():
        assert (tmp_path / f"{device}.jpg").stat().st_size > 1000
        names = [(b["kind"], b["name"]) for b in page["buttons"]]
        assert ("button", "Download all") in names
        assert ("link", "Sign up") in names
        assert all(b["x"] >= 0 and b["x"] + b["w"] <= 100.1 for b in page["buttons"])
        assert all(b["y"] >= 0 and b["y"] + b["h"] <= 100.1 for b in page["buttons"])


async def test_decoration_is_left_out_and_repeats_are_told_apart(session):
    await session.load("/", "desktop")
    await session.page.set_content("""
        <div inert><button>Preview</button></div>
        <button onclick="document.body.append('first')">Buy</button>
        <a href="#">Buy now</a>
        <button onclick="document.body.append('second')">Buy</button>""")
    found = await session.page_map(session.out_dir / "x.jpg")
    assert [(b["name"], b["nth"]) for b in found["buttons"]] == [
        ("Buy", 0),
        ("Buy now", 0),
        ("Buy", 1),
    ]
    outcome = await session.click_control("button", "Buy", 1)
    assert "second" in outcome.happened
    assert "first" not in outcome.happened


async def test_a_dead_button_is_an_issue_with_a_stable_finding(session):
    usage = Usage()
    dead = label("Download all", "Download the photos")
    result = await labels.check(
        dead, session, model(verdict("issue", fix="Start the download.")), usage
    )
    assert result["status"] == "issue"
    assert result["happened"].startswith("Nothing.")
    [finding] = session.findings
    assert result["finding_id"] == finding.id
    assert (finding.severity, finding.source) == ("high", "agent")
    assert finding.fix == "Start the download."
    assert "Expected: Download the photos\nWhat happened: Nothing." in finding.detail
    assert '2. Click the "Download all" button.' in finding.steps
    assert (usage.input_tokens, usage.cost_usd) == (100, 0.001)
    # The model's wording isn't in the id, so the next run knows it's the same problem.
    await labels.check(dead, session, model(verdict("issue", "Other words.", "Fix it.")), usage)
    assert session.findings[1].id == finding.id


async def test_a_working_link_passes(session):
    pricing = label("Pricing", "Open the pricing page", "link", "phone")
    result = await labels.check(pricing, session, model(verdict("pass")), Usage())
    assert result["status"] == "pass"
    assert "It went to " in result["happened"]
    assert "/pricing.html" in result["happened"]
    assert session.findings == []


async def test_a_blocked_write_is_never_an_issue(session):
    join = label("Join", "Sign me up")
    result = await labels.check(join, session, model(verdict("issue")), Usage())
    assert result["status"] == "blocked"
    assert "The test blocked it from sending data: POST " in result["happened"]
    assert session.findings == []


async def test_results_that_cannot_be_judged(session):
    missing = await labels.check(label("Nope", "x"), session, model(), Usage())
    assert missing["status"] == "unsure"
    assert "couldn't be found" in missing["note"]
    dead = label("Download all", "x")
    without_ai = await labels.check(dead, session, None, Usage())
    assert (without_ai["status"], session.findings) == ("unsure", [])
    assert "The AI was off" in without_ai["note"]
    unclear = await labels.check(dead, session, model(AIMessage(content="Hm.")), Usage())
    assert "didn't give a clear answer" in unclear["note"]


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


def test_labels_are_limited():
    with pytest.raises(ValidationError):
        label("x", "y" * 201)
    with pytest.raises(ValidationError):
        LABELS.validate_json('[{"device": "watch"}]')


async def test_a_run_with_labels(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    monkeypatch.setattr(cli.main, "model", lambda: model(verdict("issue", "Dead → fix it.")))

    async def out_of_steps(*args, **kwargs):
        raise GraphRecursionError("limit")

    monkeypatch.setattr(cli.main, "run", out_of_steps)
    site = cli.load_site(site_url)
    report = await cli.test_site(
        site, site_url, None, True, False, labels=[label("Download all", "Download →")]
    )
    text = report.read_text(encoding="utf-8")
    assert "## Your buttons" in text
    assert '**Issue**: "Download all" on desktop. Expected: Download →.' in text
    run = json.loads((report.parent / "report.json").read_text())
    assert run["errors"] == ["/ in chromium: the AI ran out of steps"]
    assert run["labels"][0]["finding_id"] in {f["id"] for f in run["findings"]}
