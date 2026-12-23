"""A Playwright browser session that records what goes wrong on each page."""

import os
import re
import time
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.async_api import (
    Browser,
    BrowserContext,
    ConsoleMessage,
    Dialog,
    Download,
    FileChooser,
    Page,
    Playwright,
    Request,
    Response,
    Route,
)
from playwright.async_api import Error as PlaywrightError

from agent import checks
from agent.privacy import sanitize_url
from agent.report import Finding

DEVICES = ("desktop", "phone")
ENGINES = ("chromium", "firefox", "webkit")
PROFILES = {
    ("chromium", "desktop"): "Desktop Chrome",
    ("chromium", "phone"): "Pixel 7",
    ("firefox", "desktop"): "Desktop Firefox",
    ("firefox", "phone"): "Pixel 7",
    ("webkit", "desktop"): "Desktop Safari",
    ("webkit", "phone"): "iPhone 15",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
TEXT_LIMIT = 4000
CONTROL_LIMIT = 60
SHOWN_LINES = 8
QUIET_CHANGE = "Something on the page changed, but no new text appeared."

SNAPSHOT_JS = """
(limit) => {
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
  };
  const name = (el) =>
    (el.getAttribute("aria-label") || el.innerText || el.getAttribute("title") ||
     el.getAttribute("placeholder") || el.getAttribute("name") || "").trim().replace(/\\s+/g, " ");
  const controls = [...document.querySelectorAll(
    "a[href], button, [role=button], input:not([type=hidden]), select, textarea"
  )].filter(visible).slice(0, limit).map((el) => {
    const tag = el.tagName.toLowerCase();
    const kind = tag === "a" ? "link" : tag === "input" ? `input ${el.type}` : tag;
    return `${kind}: ${name(el).slice(0, 80) || "(no name)"}`;
  });
  const headings = [...document.querySelectorAll("h1, h2, h3")].filter(visible)
    .map((h) => `${h.tagName.toLowerCase()}: ${h.innerText.trim()}`);
  return { title: document.title, text: document.body.innerText, headings, controls };
}
"""

# Lists the page's buttons and links with their boxes as percentages of the page, or returns the
# one that matches a target. Both use the same names, so a picked button is found again in any
# browser without a CSS path. Decoration that can't be clicked is left out.
BUTTONS_JS = """
(target) => {
  const usable = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && r.right > 0 && r.bottom + scrollY > 0 &&
      s.visibility !== "hidden" && s.opacity !== "0" && s.pointerEvents !== "none" &&
      !el.closest("[inert], [aria-hidden=true]");
  };
  const name = (el) =>
    (el.getAttribute("aria-label") || el.innerText || el.getAttribute("title") || el.value ||
     el.querySelector("img[alt]")?.alt || el.querySelector("svg title")?.textContent || "")
      .trim().replace(/\\s+/g, " ").slice(0, 80);
  // A link to another address is left to the broken links check. A button that's off, or already
  // chosen such as the current slide or tab, is right to do nothing.
  const worthClicking = (el) =>
    !el.disabled &&
    !el.matches("[aria-disabled=true], [aria-pressed=true], [aria-selected=true]") &&
    !(el.getAttribute("aria-current") || "false").match(/^(?!false)/) &&
    (el.tagName !== "A" || /^(#|javascript:|$)/.test(el.getAttribute("href").trim()));
  const page = document.documentElement;
  const width = page.scrollWidth, height = page.scrollHeight;
  const seen = {};
  const buttons = [];
  for (const el of document.querySelectorAll(
    "a[href], button, [role=button], [role=tab], [role=menuitem], summary, " +
    "input[type=submit], input[type=button]"
  )) {
    if (!usable(el)) continue;
    const found = { kind: el.tagName === "A" ? "link" : "button", name: name(el) };
    const key = found.kind + ":" + found.name;
    found.nth = seen[key] = (seen[key] ?? -1) + 1;
    if (target) {
      if (["kind", "name", "nth"].every((k) => target[k] === found[k])) return el;
      continue;
    }
    const r = el.getBoundingClientRect();
    buttons.push({
      ...found, html: el.outerHTML.replace(/\\s+/g, " ").slice(0, 500), clickable: worthClicking(el),
      x: ((r.x + scrollX) / width) * 100, y: ((r.y + scrollY) / height) * 100,
      w: (r.width / width) * 100, h: (r.height / height) * 100,
    });
  }
  return target ? null : { width, height, buttons };
}
"""

# Scrolls to the bottom and back, so images that load on scroll are in the picture.
SCROLL_JS = """
async () => {
  for (let i = 0; i < 20 && scrollY + innerHeight < document.body.scrollHeight - 1; i++) {
    scrollBy({ top: innerHeight, behavior: "instant" });
    await new Promise((done) => setTimeout(done, 100));
  }
  scrollTo({ top: 0, behavior: "instant" });
}
"""

STATE_JS = """
() => ({
  url: location.href, title: document.title, y: Math.round(scrollY),
  heading: document.querySelector("h1")?.innerText.trim().replace(/\\s+/g, " ") || "",
  lines: document.body.innerText.split("\\n").map((l) => l.trim()).filter(Boolean),
  html: document.documentElement.outerHTML +
    [...document.querySelectorAll("video, audio")].map((m) => m.paused + "," + m.muted) +
    (document.activeElement?.matches("input, textarea, select")
      ? document.activeElement.outerHTML : ""),
})
"""

INCOMPLETE_FORM_JS = """
(el) => !!el.form && el.type === "submit" && !el.form.noValidate && el.form.matches(":invalid")
"""


@dataclass
class Outcome:
    """What a click did, in words, whether the test blocked a change to the site's data, and
    whether nothing happened at all."""

    happened: str
    blocked: bool
    dead: bool


def describe_change(before: dict, after: dict) -> list[str]:
    """What changed on the page between two states, in plain sentences."""
    if after["url"].rstrip("#") != before["url"].rstrip("#"):
        heading = f' with the heading "{after["heading"][:80]}"' if after["heading"] else ""
        return [f"It went to {after['url']}{heading}."]
    out = []
    new = list((Counter(after["lines"]) - Counter(before["lines"])).elements())
    if new:
        shown = ", ".join(f'"{line[:80]}"' for line in new[:SHOWN_LINES])
        out.append(f"New text appeared: {shown}.")
    elif after["html"] != before["html"]:
        out.append(QUIET_CHANGE)
    if abs(after["y"] - before["y"]) > 50:
        out.append("The page scrolled.")
    return out


def safe_name(name: str) -> str:
    """Only letters, digits, dots and dashes, as Windows refuses ? : * and the like in file
    names."""
    return re.sub(r"[^\w.-]", "_", name)


def profile(playwright: Playwright, engine: str, device: str) -> dict:
    """The screen and user agent for a device. Firefox can't act as a touch phone, so it gets
    the phone's screen size only."""
    options = dict(playwright.devices[PROFILES[engine, device]])
    options.pop("default_browser_type")
    if engine == "firefox" and device == "phone":
        options = {"viewport": options["viewport"]}
    return options


class Session:
    """One browser, one tab at a time, with a desktop or phone context."""

    def __init__(
        self,
        playwright: Playwright,
        base_url: str,
        out_dir: Path,
        allow_writes=False,
        engine="chromium",
    ):
        self.playwright = playwright
        self.engine = engine
        self.base_url = base_url.rstrip("/")
        self.out_dir = out_dir
        self.allow_writes = allow_writes
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self.device = ""
        self.path = ""
        self.status = 0
        self.problems: list[str] = []
        self.blocked: list[str] = []
        self.findings: list[Finding] = []
        self.link_status: dict[str, int] = {}
        self.clicked: set[tuple[str, str]] = set()
        self.raw_paths: dict[str, str] = {}
        self.viewport = ""

    async def start(self) -> None:
        """Launch the browser. CHROMIUM_PATH points at a Chromium of your own, if set."""
        path = os.getenv("CHROMIUM_PATH") if self.engine == "chromium" else None
        launcher = getattr(self.playwright, self.engine)
        self.browser = await launcher.launch(executable_path=path or None)

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()

    async def _use_device(self, device: str) -> Page:
        if self.page and device == self.device:
            return self.page
        if self.context:
            await self.context.close()
        assert self.browser
        self.context = await self.browser.new_context(
            **profile(self.playwright, self.engine, device)
        )
        await self.context.route("**/*", self._guard)
        self.page = await self.context.new_page()
        self.page.on("console", self._console)
        self.page.on("pageerror", lambda e: self.problems.append(f"Uncaught error: {e}"))
        self.page.on("requestfailed", self._request_failed)
        self.page.on("response", self._response)
        self.device = device
        return self.page

    async def _guard(self, route: Route) -> None:
        """Stop anything that would change data: sign-ups, messages, payments."""
        request = route.request
        if self.allow_writes or request.method in SAFE_METHODS:
            await route.continue_()
            return
        self.blocked.append(f"{request.method} {request.url}")
        await route.abort("blockedbyclient")

    def _console(self, message: ConsoleMessage) -> None:
        if message.type == "error" and "BLOCKED_BY_CLIENT" not in message.text:
            self.problems.append(message.text)

    def _request_failed(self, request: Request) -> None:
        reason = request.failure or ""
        if "BLOCKED_BY_CLIENT" in reason or "ERR_ABORTED" in reason:
            return
        self.problems.append(f"Request failed: {request.method} {request.url} ({reason})")

    def _response(self, response: Response) -> None:
        if response.status >= 400:
            self.problems.append(
                f"HTTP {response.status}: {response.request.method} {response.url}"
            )

    def url(self, path: str) -> str:
        return urljoin(self.base_url + "/", path.lstrip("/"))

    def click_steps(self, element: str) -> str:
        """How to repeat a click on the open page."""
        return (
            f"1. Open {self.url(self.path)} on a {self.device} screen ({self.viewport}) in "
            f"{self.engine}.\n2. Click {element}."
        )

    def same_site(self, url: str) -> bool:
        return urlparse(url).netloc == urlparse(self.base_url).netloc

    async def load(self, path: str, device: str) -> float:
        """Open a page and return how many seconds it took. The path may be the masked form of
        a private link opened before, as the model only sees that."""
        raw = self.raw_paths.get(path, path)
        self.path = sanitize_url(raw)
        self.raw_paths[self.path] = raw
        page = await self._use_device(device)
        self.problems = []
        self.blocked = []
        started = time.monotonic()
        response = await page.goto(self.url(raw), wait_until="load")
        seconds = time.monotonic() - started
        await page.wait_for_timeout(1500)
        self.status = response.status if response else 0
        size = page.viewport_size
        self.viewport = f"{size['width']}x{size['height']}" if size else ""
        return seconds

    async def open(self, path: str, device: str) -> str:
        """Open a page, run the automatic checks on it and return a snapshot."""
        seconds = await self.load(path, device)
        for finding in await checks.run(self, seconds):
            finding = replace(finding, browser=self.engine, viewport=self.viewport)
            if finding not in self.findings:
                self.findings.append(finding)
        suffix = "" if self.engine == "chromium" else f"-{self.engine}"
        await self.screenshot(f"{self.page_name}-{device}{suffix}")
        return await self.snapshot()

    @property
    def page_name(self) -> str:
        return urlparse(self.path).path.strip("/") or "home"

    async def click(self, name: str) -> str:
        """Click the button or link with this name, or else the text."""
        assert self.page
        page = self.page
        target = (
            page.get_by_role("button", name=name)
            .or_(page.get_by_role("link", name=name))
            .or_(page.get_by_text(name, exact=True))
        )
        try:
            await target.first.click(timeout=5000)
        except PlaywrightError as e:
            return f"Could not click {name!r}: {str(e).splitlines()[0]}"
        await page.wait_for_timeout(1500)
        return await self.snapshot()

    async def page_map(self) -> dict:
        """Save a picture of the whole page and return its name and where the page's buttons and
        links are."""
        assert self.page
        await self.page.evaluate(SCROLL_JS)
        await self.page.wait_for_timeout(500)
        found = await self.page.evaluate(BUTTONS_JS, None)
        picture = f"buttons-{safe_name(self.page_name)}-{self.device}.jpg"
        await self.page.screenshot(
            path=self.out_dir / "screenshots" / picture, full_page=True, type="jpeg", quality=75
        )
        return {"page": self.path, "device": self.device, "picture": picture, **found}

    async def click_control(self, kind: str, name: str, nth: int) -> Outcome | None:
        """Click exactly one button or link from the page map, and say what happened. None if
        it isn't there or can't be clicked."""
        assert self.page and self.context
        page = self.page
        target = {"kind": kind, "name": name, "nth": nth}
        element = (await page.evaluate_handle(BUTTONS_JS, target)).as_element()
        if element is None:
            return None
        tabs: list[Page] = []
        blocked: list[str] = []
        loaded: list[str] = []
        other: list[str] = []

        def on_tab(tab: Page) -> None:
            tabs.append(tab)

        def on_request(request: Request) -> None:
            # Analytics pings aren't what the visitor asked the button to do.
            if request.method not in SAFE_METHODS and request.resource_type != "ping":
                blocked.append(f"{request.method} {request.url}")
            elif request.method in SAFE_METHODS and request.resource_type in (
                "fetch",
                "xhr",
                "script",
            ):
                loaded.append(request.url)

        def on_download(download: Download) -> None:
            other.append(f"It started a download of {download.suggested_filename}.")

        def on_file_chooser(_: FileChooser) -> None:
            other.append("It opened a file picker.")

        async def on_dialog(dialog: Dialog) -> None:
            other.append(f'It showed a message: "{dialog.message[:80]}".')
            await dialog.dismiss()

        self.context.on("page", on_tab)
        page.on("request", on_request)
        page.on("download", on_download)
        page.on("filechooser", on_file_chooser)
        page.on("dialog", on_dialog)
        try:
            await element.scroll_into_view_if_needed(timeout=5000)
            await page.wait_for_timeout(300)
            incomplete = await element.evaluate(INCOMPLETE_FORM_JS)
            before = await page.evaluate(STATE_JS)
            await element.click(timeout=5000)
            await page.wait_for_timeout(600)
            await page.wait_for_load_state("load")
            soon = await page.evaluate(STATE_JS)
            await page.wait_for_timeout(900)
            await page.wait_for_load_state("load")
            after = await page.evaluate(STATE_JS)
        except PlaywrightError:
            return None
        finally:
            self.context.remove_listener("page", on_tab)
            page.remove_listener("request", on_request)
            page.remove_listener("download", on_download)
            page.remove_listener("filechooser", on_file_chooser)
            page.remove_listener("dialog", on_dialog)
        # A page that first moves later, with nothing loading, moved by itself, such as a slideshow.
        by_itself = not describe_change(before, soon) and not (loaded or blocked)
        happened = [] if by_itself else describe_change(before, after)
        for tab in tabs:
            happened.append(f"It opened a new tab at {tab.url}.")
            await tab.close()
        happened += other
        if blocked and not self.allow_writes:
            happened.append(f"The test blocked it from sending data: {blocked[0]}.")
        if incomplete and happened in ([], [QUIET_CHANGE]):
            happened = ["The browser asked for the form's missing fields."]
        if not happened and loaded:
            happened.append("It loaded data, but nothing on the page changed.")
        return Outcome(
            " ".join(happened) or "Nothing. The page didn't move, open anything or change.",
            blocked=bool(blocked) and not self.allow_writes,
            dead=not happened,
        )

    async def fill(self, field: str, value: str) -> str:
        """Type into the field with this label or placeholder."""
        assert self.page
        page = self.page
        target = page.get_by_label(field).or_(page.get_by_placeholder(field))
        try:
            await target.first.fill(value, timeout=5000)
        except PlaywrightError as e:
            return f"Could not fill {field!r}: {str(e).splitlines()[0]}"
        return f"Filled {field!r}."

    async def screenshot(self, name: str) -> Path:
        """Save a full-page screenshot."""
        assert self.page
        path = self.out_dir / "screenshots" / f"{safe_name(name)}.png"
        await self.page.screenshot(path=path, full_page=True)
        return path

    async def snapshot(self) -> str:
        """Describe the current page in text for the model, with private links masked."""
        assert self.page
        data = await self.page.evaluate(SNAPSHOT_JS, CONTROL_LIMIT)
        parts = [
            f"URL: {self.page.url} ({self.device}, HTTP {self.status})",
            f"Title: {data['title']}",
            "Headings:\n" + "\n".join(data["headings"]),
            "Controls:\n" + "\n".join(data["controls"]),
            "Text:\n" + data["text"][:TEXT_LIMIT],
        ]
        if self.problems:
            parts.append("Errors so far:\n" + "\n".join(self.problems[-10:]))
        if self.blocked:
            parts.append("Blocked (writes are off):\n" + "\n".join(self.blocked[-5:]))
        return sanitize_url("\n\n".join(parts))
