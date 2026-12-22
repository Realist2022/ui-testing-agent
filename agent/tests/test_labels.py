import json
from typing import Literal

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from agent import labels
from agent.report import Label, Usage
from agent.tests.test_agent import USAGE, StubModel


def label(
    name,
    expected,
    kind: Literal["button", "link"] = "button",
    device: Literal["desktop", "phone"] = "desktop",
    nth=0,
):
    return Label(page="/", device=device, kind=kind, name=name, nth=nth, expected=expected)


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
    assert "no OpenRouter key" in without_ai["note"]
    unclear = await labels.check(dead, session, model(AIMessage(content="Hm.")), Usage())
    assert "didn't give a clear answer" in unclear["note"]


def test_labels_are_limited():
    for wrong in ("", "y" * 201):
        with pytest.raises(ValidationError):
            label("x", wrong)


async def test_recheck_writes_its_result(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(labels.main, "model", lambda: model(verdict("issue")))
    out = tmp_path / "result.json"
    await labels.recheck(site_url, label("Download all", "Download"), "chromium", out)
    result = json.loads(out.read_text())
    assert result["label"]["status"] == "issue"
    assert result["findings"][0]["id"] == result["label"]["finding_id"]
    assert result["usage"] == {"input_tokens": 100, "output_tokens": 20, "cost_usd": 0.001}


def test_a_masked_page_opens_its_real_link(monkeypatch):
    monkeypatch.setenv("SNAPSHARE_GUEST_LINK", "/guest/x?k=secretkey123")
    url = "https://www.mysnapshare.com"
    assert labels.real_path(url, "/guest/x?k=***") == "/guest/x?k=secretkey123"
    assert labels.real_path(url, "/about") == "/about"
