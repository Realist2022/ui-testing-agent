import json

from playwright.async_api import Error as PlaywrightError

from agent import __main__ as cli
from agent.browser import ENGINES, Session


def test_snapshare_skips_links_that_are_not_set(monkeypatch):
    monkeypatch.delenv("SNAPSHARE_GUEST_LINK", raising=False)
    monkeypatch.setenv("SNAPSHARE_LIVE_LINK", "/live/abc?k=1")
    site = cli.load_site("snapshare")
    assert site["url"] == "https://www.mysnapshare.com"
    chosen, skipped = cli.pages(site, None)
    assert [p["path"] for p in chosen] == [
        "/",
        "/about",
        "/gallery",
        "/contact-us",
        "/live/abc?k=1",
    ]
    assert skipped == ["SNAPSHARE_GUEST_LINK: set it in .env to test this page"]


def test_one_page():
    site = cli.load_site(str(cli.ROOT / "data" / "sites" / "example.json"))
    assert cli.pages(site, "/")[0][0]["path"] == "/"
    assert cli.pages(site, "/other")[0] == [
        {"path": "/other", "goal": "Work as a visitor would expect."}
    ]


async def test_checks_only_run(site_url, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    site = {
        "name": "Snap Test",
        "url": site_url,
        "about": "x",
        "pages": [{"path": "/", "goal": "x"}],
    }
    report = await cli.test_site(site, site_url, None, use_agent=False, allow_writes=False)
    assert report.parent.parent == tmp_path / "reports" / "snap-test"
    text = report.read_text()
    assert "# Snap Test: UI test report" in text
    assert "### Broken links" in text
    assert (report.parent / "screenshots" / "home-phone.png").exists()
    run = json.loads((report.parent / "report.json").read_text())
    assert run["site"] == "Snap Test"
    assert "home-phone.png" in run["screenshots"]
    assert any(f["title"] == "Broken links" for f in run["findings"])


def test_a_url_is_a_site():
    site = cli.load_site("http://localhost:3000/")
    assert site["name"] == "localhost:3000"
    assert site["url"] == "http://localhost:3000"
    assert site["pages"] == [{"path": "/", "goal": "Work as a visitor would expect."}]
    known = cli.load_site("https://mysnapshare.com")
    assert known["name"] == "My SnapShare"
    assert known["url"] == "https://mysnapshare.com"


async def test_one_browser_failing_keeps_the_others(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    start, open_page = Session.start, Session.open

    async def fake_start(self):
        if self.engine == "firefox":
            raise PlaywrightError("Executable doesn't exist")
        engine, self.engine = self.engine, "chromium"
        await start(self)
        self.engine = engine

    async def fake_open(self, path, device):
        if self.engine == "webkit":
            raise PlaywrightError("Timeout 30000ms exceeded.\nmore")
        return await open_page(self, path, device)

    monkeypatch.setattr(Session, "start", fake_start)
    monkeypatch.setattr(Session, "open", fake_open)
    site = cli.load_site(site_url)
    report = await cli.test_site(site, site_url, None, False, False, ENGINES)
    assert report.parent.parent == tmp_path / f"127-0-0-1-{site_url.rsplit(':', 1)[1]}"
    run = json.loads((report.parent / "report.json").read_text())
    assert run["browsers"] == ["chromium", "firefox", "webkit"]
    assert run["errors"] == [
        "firefox: couldn't start (Executable doesn't exist)",
        "/ in webkit: Timeout 30000ms exceeded.",
    ]
    assert {f["browser"] for f in run["findings"]} == {"chromium"}
    assert run["tokens"] == {"input": 0, "output": 0}
    assert run["estimated_cost_usd"] == 0
    assert run["dismissed_finding_ids"] == []
    assert run["duration_seconds"] > 0
    assert all(len(f["id"]) == 12 for f in run["findings"])


async def test_a_private_site_address_is_masked_in_the_report(site_url, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    link = f"{site_url}/pricing.html?k=secretkey123"
    report = await cli.test_site(cli.load_site(link), link, None, False, False)
    assert "secretkey123" not in report.read_text(encoding="utf-8")
    assert "secretkey123" not in (report.parent / "report.json").read_text()
