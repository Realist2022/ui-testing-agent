from datetime import datetime

from agent.report import Finding, Usage, render


def test_merges_devices_and_orders_by_severity():
    findings = [
        Finding("/", "desktop", "low", "Small", "d", "f"),
        Finding("/", "desktop", "high", "Broken", "d", "f"),
        Finding("/", "phone", "high", "Broken", "d", "f"),
    ]
    report = render("Site", findings, "http://x", datetime(2026, 1, 1), {}, ["LIVE_LINK: not set"])
    assert "Found: 1 high, 0 medium, 1 low" in report
    assert "on desktop, phone (automatic check)" in report
    assert report.index("## High") < report.index("## Low")
    assert "- LIVE_LINK: not set" in report


def test_empty_report():
    assert "No problems found." in render("Site", [], "http://x", datetime(2026, 1, 1), {}, [])


def test_merges_browsers_and_keeps_ids_stable():
    chromium = Finding("/", "desktop", "high", "Broken", "d", "f")
    firefox = Finding("/", "phone", "high", "Broken", "d", "f", browser="firefox")
    assert chromium.id == firefox.id
    assert chromium.id != Finding("/about", "desktop", "high", "Broken", "d", "f").id
    report = render(
        "Site",
        [chromium, firefox],
        "http://x",
        datetime(2026, 1, 1),
        {},
        [],
        ["webkit: couldn't start"],
        12.3,
        Usage(cost_usd=0.0123),
    )
    assert "on desktop, phone in chromium, firefox (automatic check)" in report
    assert "Took: 12 seconds, AI cost $0.0123" in report
    assert "- webkit: couldn't start" in report
