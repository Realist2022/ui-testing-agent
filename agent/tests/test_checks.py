from agent import checks


def titles(findings):
    return {f.title for f in findings}


async def test_planted_problems_on_phone(session):
    await session.open("/", "phone")
    found = titles(session.findings)
    assert {
        "Errors in the browser",
        "Images that don't load",
        "Page scrolls sideways",
        "Form fields without a label",
        "Buttons or links with no name",
        "Images without alt text",
        "Tap targets smaller than 24px",
        "Broken links",
    } <= found
    scroll = next(f for f in session.findings if f.title == "Page scrolls sideways")
    assert scroll.severity == "medium"
    assert "too wide for phones" in scroll.detail


async def test_clean_page(session):
    await session.open("/pricing.html", "desktop")
    assert session.findings == []
    assert (session.out_dir / "screenshots" / "pricing.html-desktop.png").exists()


async def test_screenshot_name_from_a_private_link(session, site_url):
    # A private link is a full URL with a key; Windows can't save ? in a file name,
    # and the key shouldn't end up in one either.
    await session.open(f"{site_url}/pricing.html?k=secret", "desktop")
    names = [p.name for p in (session.out_dir / "screenshots").iterdir()]
    assert names == ["pricing.html-desktop.png"]


async def test_missing_page(session):
    await session.open("/nope", "desktop")
    assert "Page returns HTTP 404" in titles(session.findings)


def test_findings_from_bare_page():
    metrics = {
        "title": "",
        "lang": "",
        "description": "",
        "h1": 0,
        "overflow": 0,
        "wide": [],
        "noAlt": [],
        "broken": [],
        "unnamed": [],
        "unlabelled": [],
        "small": [],
        "links": [],
    }
    found = titles(checks.findings_from(metrics, "/", "desktop", 200, 9.0, []))
    assert found == {
        "Page has no title",
        "No meta description",
        "Page has 0 main headings (h1)",
        "No page language",
        "Slow to load",
    }
