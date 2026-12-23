"""Automatic checks that run on every page without a model."""

from typing import TYPE_CHECKING, Any

from agent.privacy import sanitize_url
from agent.report import Finding

if TYPE_CHECKING:
    from agent.browser import Session

SLOW_SECONDS = 5
SHOWN = 5
CLICK_LIMIT = 20

METRICS_JS = """
() => {
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
  };
  const named = (el) =>
    (el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.innerText ||
     el.getAttribute("title") || el.querySelector("img[alt]:not([alt=''])") ||
     el.querySelector("svg title"))
  const describe = (el) => el.outerHTML.replace(/\\s+/g, " ").slice(0, 120);
  const width = document.documentElement.clientWidth;
  const images = [...document.images].filter(visible);
  const controls = [...document.querySelectorAll("a[href], button, [role=button]")].filter(visible);
  const inputs = [...document.querySelectorAll(
    "input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea"
  )].filter(visible);
  return {
    title: document.title,
    lang: document.documentElement.lang,
    description: document.querySelector("meta[name=description]")?.content || "",
    h1: [...document.querySelectorAll("h1")].filter(visible).length,
    overflow: document.documentElement.scrollWidth - width,
    wide: [...document.body.querySelectorAll("*")].filter(visible)
      .filter((el) => el.getBoundingClientRect().right > width + 1)
      .filter((el) => !el.parentElement || el.parentElement.getBoundingClientRect().right <= width + 1)
      .map(describe),
    noAlt: images.filter((i) => !i.hasAttribute("alt")).map((i) => i.currentSrc || i.src),
    broken: images.filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.currentSrc || i.src),
    unnamed: controls.filter((el) => !named(el)).map(describe),
    unlabelled: inputs.filter((el) => !(el.labels?.length || el.getAttribute("aria-label") ||
      el.getAttribute("aria-labelledby"))).map(describe),
    small: controls.filter((el) => {
      const r = el.getBoundingClientRect();
      return r.width < 24 || r.height < 24;
    }).map(describe),
    links: [...new Set([...document.querySelectorAll("a[href]")].map((a) => a.href))],
  };
}
"""


def _list(items: list[str]) -> str:
    more = f"\n- and {len(items) - SHOWN} more" if len(items) > SHOWN else ""
    return "\n".join(f"- `{item}`" for item in items[:SHOWN]) + more


def findings_from(
    m: dict[str, Any], page: str, device: str, status: int, seconds: float, problems: list[str]
) -> list[Finding]:
    """Turn the page's measurements into findings."""
    out: list[Finding] = []

    def add(severity: str, title: str, detail: str, fix: str) -> None:
        out.append(Finding(page, device, severity, title, detail, fix))

    if status >= 400:
        add(
            "high",
            f"Page returns HTTP {status}",
            f"`{page}` answered {status}.",
            "Make the page load, or remove links to it.",
        )
    if problems:
        add(
            "high",
            "Errors in the browser",
            _list(list(dict.fromkeys(p.splitlines()[0][:200] for p in problems))),
            "Fix the error or the failing request; open the browser console on this page to see it.",
        )
    if m["broken"]:
        add(
            "high",
            "Images that don't load",
            _list(m["broken"]),
            "Fix the image path or upload the missing file.",
        )
    if m["overflow"] > 1:
        add(
            "medium" if device == "phone" else "low",
            "Page scrolls sideways",
            f"The page is {m['overflow']}px wider than the screen. Elements that stick out:\n{_list(m['wide'])}",
            "Give these elements a max width (for example `max-w-full`) or let them wrap.",
        )
    if m["unlabelled"]:
        add(
            "medium",
            "Form fields without a label",
            _list(m["unlabelled"]),
            "Add a `<label>` or an `aria-label` to each field; a placeholder isn't a label.",
        )
    if m["unnamed"]:
        add(
            "medium",
            "Buttons or links with no name",
            f"Screen readers announce these as just 'button' or 'link':\n{_list(m['unnamed'])}",
            "Add visible text or an `aria-label`.",
        )
    if m["noAlt"]:
        add(
            "low",
            "Images without alt text",
            _list(m["noAlt"]),
            'Add `alt` text, or `alt=""` if the image is decoration.',
        )
    if device == "phone" and m["small"]:
        add(
            "low",
            "Tap targets smaller than 24px",
            _list(m["small"]),
            "Make these at least 24x24px (44x44px is better for thumbs).",
        )
    if not m["title"]:
        add(
            "medium",
            "Page has no title",
            "The browser tab and search results show no title.",
            "Set a title in the page's metadata.",
        )
    if not m["description"]:
        add(
            "low",
            "No meta description",
            "Search results and link previews have no summary.",
            "Add a description in the page's metadata.",
        )
    if m["h1"] != 1:
        add(
            "low",
            f"Page has {m['h1']} main headings (h1)",
            "A page should have exactly one h1.",
            "Use one h1 for the page's main heading and h2 for sections.",
        )
    if not m["lang"]:
        add(
            "low",
            "No page language",
            "`<html>` has no `lang` attribute.",
            'Add `lang="en"` to `<html>`.',
        )
    if seconds > SLOW_SECONDS:
        add(
            "medium",
            "Slow to load",
            f"The page took {seconds:.1f}s to load, over the limit of {SLOW_SECONDS}s.",
            "Check large images, videos and blocking scripts.",
        )
    return out


async def broken_links(session: "Session", links: list[str]) -> list[str]:
    """Return this site's links that answer with an error.

    Each link is fetched once per run, so a broken link in the footer shows up once.
    """
    broken = []
    assert session.context
    for link in {link.split("#")[0] for link in links if session.same_site(link)}:
        if link in session.link_status:
            continue
        response = await session.context.request.get(link, max_redirects=5)
        session.link_status[link] = response.status
        if response.status >= 400:
            broken.append(f"{link} (HTTP {response.status})")
    return sorted(broken)


async def run(session: "Session", seconds: float) -> list[Finding]:
    """Measure the open page and return what's wrong with it."""
    assert session.page
    m = await session.page.evaluate(METRICS_JS)
    out = findings_from(m, session.path, session.device, session.status, seconds, session.problems)
    broken = await broken_links(session, m["links"])
    if broken:
        out.append(
            Finding(
                session.path,
                session.device,
                "high",
                "Broken links",
                _list(broken),
                "Point these links at pages that exist.",
            )
        )
    return out


def dead_title(name: str) -> str:
    return f'"{name}" does nothing when clicked' if name else "A button with no name does nothing"


async def dead_buttons(session: "Session") -> dict[str, Any]:
    """Click the open page's buttons, and links that lead nowhere else, and record each one that
    does nothing. Returns the picture and boxes of the page's buttons with what each did.

    A button repeated on the page, or already clicked on another page such as one in the header,
    is clicked once. The page is loaded again after a click that changed it."""
    page_map = await session.page_map()
    names: set[tuple[str, str]] = set()
    clicks = 0
    changed = False
    for b in page_map["buttons"]:
        html, clickable = b.pop("html"), b.pop("clickable")
        kind, name = b["kind"], b["name"]
        b.update(name=sanitize_url(name), status="skipped", happened="")
        repeat = (kind, name or html)
        seen = (session.device, html)
        if not clickable or repeat in names or seen in session.clicked or clicks == CLICK_LIMIT:
            continue
        names.add(repeat)
        session.clicked.add(seen)
        clicks += 1
        if changed:
            await session.load(session.path, session.device)
        outcome = await session.click_control(kind, name, b["nth"])
        if outcome and outcome.dead:
            # Once more, in case the page wasn't ready for the first click.
            outcome = await session.click_control(kind, name, b["nth"])
        changed = outcome is None or not outcome.dead
        if outcome is None:
            continue
        b.update(
            status="dead" if outcome.dead else "works", happened=sanitize_url(outcome.happened)
        )
        if outcome.dead:
            element = f'the "{name}" {kind}' if name else html[:120]
            session.findings.append(
                Finding(
                    session.path,
                    session.device,
                    "high",
                    dead_title(name),
                    "Clicking it doesn't move the page, open anything or change it.",
                    "Make it do what a visitor would expect, or remove it.",
                    browser=session.engine,
                    viewport=session.viewport,
                    element=element,
                    steps=session.click_steps(element),
                )
            )
    return page_map
