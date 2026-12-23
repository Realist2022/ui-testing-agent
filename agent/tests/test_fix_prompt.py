import re

from agent import checks
from agent.fix_prompt import batch_prompt, fix_prompt
from agent.report import Finding

SITE = "https://snap.test"


def assert_complete(prompt, finding):
    assert f"Fix: {finding.title}" in prompt
    assert finding.detail in prompt
    assert finding.fix in prompt
    assert "## Done when" in prompt
    assert "None" not in prompt
    for line in prompt.splitlines():
        assert not re.match(r"(Page|Seen on|Found by|Element):\s*$", line), line


async def test_every_planted_check_on_the_eval_site(session, site_url):
    await session.open("/", "phone")
    assert len({f.title for f in session.findings}) >= 8
    for f in session.findings:
        prompt = fix_prompt([f], site_url)
        assert_complete(prompt, f)
        assert f"Page: {site_url}/" in prompt
        assert "Seen on: phone (412x839) in chromium" in prompt
        assert f"1. Open {site_url}/ on a phone screen (412x839) in chromium." in prompt
        assert "Found by: rule-based test (no AI)" in prompt


def test_checks_the_eval_site_does_not_plant():
    metrics = {
        "title": "",
        "lang": "",
        "description": "",
        "h1": 2,
        "overflow": 0,
        "wide": [],
        "noAlt": [],
        "broken": [],
        "unnamed": [],
        "unlabelled": [],
        "small": [],
        "links": [],
    }
    found = checks.findings_from(metrics, "/gone", "desktop", 404, 9.0, [])
    assert {"Page returns HTTP 404", "Page has no title", "Page has 2 main headings (h1)"} <= {
        f.title for f in found
    }
    assert any("slow" in f.title.lower() or "second" in f.title.lower() for f in found)
    for f in found:
        prompt = fix_prompt([f], SITE)
        assert_complete(prompt, f)
        # Without a viewport, as in reports from before it was recorded.
        assert "Seen on: desktop in chromium" in prompt
        assert "1. Open https://snap.test/gone on a desktop screen in chromium." in prompt


def test_one_problem_on_several_devices_and_browsers():
    f = Finding("/a", "desktop", "high", "Broken links", "- `/x`", "Fix.", viewport="1280x720")
    phone = Finding(
        "/a",
        "phone",
        "high",
        "Broken links",
        "- `/x`",
        "Fix.",
        browser="webkit",
        viewport="393x659",
    )
    prompt = fix_prompt([f, phone], SITE)
    assert "Seen on: desktop (1280x720), phone (393x659) in chromium, webkit" in prompt
    assert "no longer shows on /a on desktop, phone in chromium, webkit." in prompt


def test_ai_finding_with_and_without_the_optional_fields():
    bare = Finding(
        "/", "phone", "medium", "Download does nothing", "No feedback.", "Say why.", "agent"
    )
    prompt = fix_prompt([bare], SITE)
    assert_complete(prompt, bare)
    assert "Found by: AI review" in prompt
    assert "Element" not in prompt
    full = Finding(
        "/",
        "phone",
        "medium",
        "Download does nothing",
        "No feedback.",
        "Say why.",
        "agent",
        element="the Download all button",
        steps="1. Open the home page.\n2. Tap Download all.",
    )
    prompt = fix_prompt([full], SITE)
    assert "Element: the Download all button" in prompt
    assert "2. Tap Download all." in prompt
    assert "1. Open https://snap.test/" not in prompt


def test_private_links_stay_masked():
    secret = "https://snap.test/live/0b1c2d3e-4f50-4a6b-8c7d-9e0f1a2b3c4d?k=hunter2"
    f = Finding(
        secret,
        "phone",
        "high",
        "Broken links",
        f"- `{secret}`",
        "Fix.",
        "agent",
        steps=f"1. Open {secret}",
        element=f"the link to {secret}",
    )
    prompt = fix_prompt([f], SITE)
    assert "hunter2" not in prompt
    assert "4f50-4a6b" not in prompt
    assert "k=***" in prompt


def test_batch():
    broken = Finding("/", "desktop", "high", "Broken links", "- `/x`", "Fix.")
    findings = [
        broken,
        Finding("/", "phone", "high", "Broken links", "- `/x`", "Fix.", browser="firefox"),
        Finding("/about", "desktop", "high", "Broken links", "- `/x`", "Fix."),
        Finding("/", "desktop", "high", "Broken links", "- `/y`", "Fix."),
        Finding("/", "desktop", "low", "Small", "d", "f"),
        Finding("/", "desktop", "high", "Dismissed", "d", "f"),
    ]
    dismissed = [findings[-1].id]
    findings = [(f.id, f) for f in findings]
    prompt = batch_prompt(findings, SITE, "Snap", "2026-01-01T10:00:00", dismissed)
    assert prompt.startswith("# Fix 3 high-severity problems on Snap")
    assert prompt.count("## 1. Fix: Broken links") == 1
    assert prompt.count("Fix: Broken links") == 3
    assert "### What's wrong" in prompt
    assert "Seen on: desktop, phone in chromium, firefox" in prompt
    assert "Small" not in prompt
    assert "Dismissed" not in prompt
    one = batch_prompt([(broken.id, broken)], SITE, "Snap", "2026-01-01", [])
    assert one.startswith("# Fix 1 high-severity problem on Snap")
    assert batch_prompt(findings[-2:], SITE, "Snap", "2026-01-01", dismissed) == ""
