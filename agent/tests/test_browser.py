from agent.browser import profile


async def test_snapshot_lists_controls(session):
    text = await session.open("/", "desktop")
    assert "Title: SnapTest" in text
    assert "button: Download all" in text
    assert "link: Sign up" in text
    assert "Failed to load the gallery" in text


async def test_load_time_leaves_out_the_agents_own_pause(session):
    assert await session.load("/", "desktop") < 1.5


async def test_click_and_fill(session):
    await session.open("/", "desktop")
    assert await session.fill("Your email", "guest@example.com") == "Filled 'Your email'."
    text = await session.click("Pricing")
    assert "There is no free plan" in text
    assert (await session.click("Nothing here")).startswith("Could not click")
    assert (await session.fill("Nothing here", "x")).startswith("Could not fill")


async def test_writes_are_blocked(session):
    await session.open("/", "desktop")
    await session.fill("Your email", "guest@example.com")
    text = await session.click("Join")
    assert session.blocked[0].startswith("POST ")
    assert "Blocked (writes are off)" in text


def test_profiles(session):
    devices = session.playwright
    assert profile(devices, "chromium", "phone")["is_mobile"]
    assert "iPhone" in profile(devices, "webkit", "phone")["user_agent"]
    assert profile(devices, "firefox", "phone") == {"viewport": {"width": 412, "height": 839}}
    assert "Firefox" in profile(devices, "firefox", "desktop")["user_agent"]
