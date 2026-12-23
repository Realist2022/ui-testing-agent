"""Bug reports for AI coding tools, built from a run's findings. No model is called."""

from urllib.parse import urljoin

from agent.report import SEVERITIES, Finding


def _unique(values: list[str]) -> list[str]:
    return [v for i, v in enumerate(values) if v and v not in values[:i]]


def _url(base_url: str, page: str) -> str:
    return page if page.startswith(("http://", "https://")) else urljoin(base_url + "/", page)


def fix_prompt(findings: list[Finding], base_url: str, level: int = 1, number: str = "") -> str:
    """One problem as Markdown, from the findings that share its id: the same problem on each
    device and browser it was seen on. A line with no evidence behind it is left out."""
    f = findings[0]
    url = _url(base_url, f.page)
    devices = _unique([x.device for x in findings])
    browsers = _unique([x.browser for x in findings])
    screens = [
        f"{d} ({', '.join(_unique([x.viewport for x in findings if x.device == d]))})"
        if any(x.viewport for x in findings if x.device == d)
        else d
        for d in devices
    ]
    size = f" ({f.viewport})" if f.viewport else ""
    steps = f.steps or f"1. Open {url} on a {f.device} screen{size} in {f.browser}."
    h = "#" * level
    lines = [
        f"{h} {number}Fix: {f.title}",
        "",
        f"Page: {url}  ",
        f"Seen on: {', '.join(screens)} in {', '.join(browsers)}  ",
        f"Found by: {'AI review' if f.source == 'agent' else 'rule-based test (no AI)'}",
    ]
    if f.element:
        lines[-1] += "  "
        lines.append(f"Element: {f.element}")
    sub = h + "#"
    lines += [
        "",
        f"{sub} What's wrong",
        f.detail,
        "",
        f"{sub} Steps to reproduce",
        steps,
        "",
        f"{sub} Suggested fix",
        f.fix,
        "",
        f"{sub} Done when",
        f"- The problem above no longer shows on {f.page} on {', '.join(devices)} in "
        f"{', '.join(browsers)}.",
        "- Desktop and phone layouts elsewhere on the page, and other pages, are unchanged.",
    ]
    return "\n".join(lines)


def grouped(findings: list[tuple[str, Finding]]) -> dict[str, list[Finding]]:
    """Findings by their id, most severe first. The ids are passed in, as a saved report's ids
    are what its dismissals refer to."""
    groups: dict[str, list[Finding]] = {}
    for id, f in sorted(findings, key=lambda x: SEVERITIES.index(x[1].severity)):
        groups.setdefault(id, []).append(f)
    return groups


def batch_prompt(
    findings: list[tuple[str, Finding]],
    base_url: str,
    site: str,
    started: str,
    dismissed: list[str],
    severity: str = "high",
) -> str:
    """Every problem of one severity in a run that hasn't been dismissed, as one prompt, or ""
    if there are none."""
    chosen = [(id, f) for id, f in findings if f.severity == severity and id not in dismissed]
    groups = list(grouped(chosen).values())
    if not groups:
        return ""
    count = f"{len(groups)} {severity}-severity problem{'s' if len(groups) > 1 else ''}"
    lines = [f"# Fix {count} on {site}", "", f"Found by a UI test of {base_url} on {started}."]
    for i, group in enumerate(groups, 1):
        lines += ["", fix_prompt(group, base_url, level=2, number=f"{i}. ")]
    return "\n".join(lines)
