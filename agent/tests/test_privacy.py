from agent.privacy import sanitize_url
from agent.report import Finding

GUEST = "https://example.com/guest/bf8426df-2e2b-4aa0-9468-3c0233367668?k=ncxlZev2n7C9057doYZcBg"


def test_masks_keys_and_uuids():
    assert sanitize_url(GUEST) == "https://example.com/guest/bf84...7668?k=***"


def test_masks_every_secret_param():
    url = "/x?page=2&TOKEN=abc&code=123&password=p&auth=a&signature=s&secret=z&key=y"
    assert sanitize_url(url) == (
        "/x?page=2&TOKEN=***&code=***&password=***&auth=***&signature=***&secret=***&key=***"
    )


def test_shortens_long_tokens_in_the_path():
    assert sanitize_url("/e/a1b2c3d4e5f6a7b8c9d0e1/live") == "/e/a1b2...d0e1/live"


def test_leaves_ordinary_links_alone():
    for url in ("/about", "/contact-us?ref=home", "/photographyforweddingsandparties", "/a.png"):
        assert sanitize_url(url) == url


def test_works_on_text():
    text = f"HTTP 404: GET {GUEST} and the live page"
    assert (
        sanitize_url(text)
        == "HTTP 404: GET https://example.com/guest/bf84...7668?k=*** and the live page"
    )


def test_findings_are_masked_and_keep_one_id():
    finding = Finding(GUEST, "desktop", "high", "Broken", f"Request failed: {GUEST}", "f")
    assert finding.page == "https://example.com/guest/bf84...7668?k=***"
    assert "ncxl" not in finding.detail
    assert finding.id == Finding(GUEST, "phone", "high", "Broken", finding.detail, "f").id


async def test_private_link_is_masked_but_still_opens(session, site_url):
    link = f"{site_url}/pricing.html?k=secretkey123"
    text = await session.open(link, "desktop")
    masked = f"{site_url}/pricing.html?k=***"
    assert session.path == masked
    assert "secretkey123" not in text
    # The model only sees the masked link, and opening it goes to the real one.
    await session.open(masked, "phone")
    assert session.page and session.page.url == link
