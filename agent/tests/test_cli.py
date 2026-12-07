import json

from agent import __main__ as cli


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
