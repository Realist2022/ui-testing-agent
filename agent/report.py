"""Findings and the Markdown report."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter

from agent.privacy import sanitize_url

SEVERITIES = ("high", "medium", "low")
MAX_LABELS = 5
LABEL_STATUS = {
    "pass": "Works",
    "issue": "Issue",
    "blocked": "Blocked for safety",
    "unsure": "Not sure",
}


class Label(BaseModel):
    """A button or link, found by its kind, its name and its place among those with the same
    name, and what the user expects it to do."""

    device: Literal["desktop", "phone"]
    kind: Literal["button", "link"]
    name: str = Field(max_length=80)
    nth: int = Field(ge=0)
    expected: str = Field(min_length=1, max_length=200)


LABELS = TypeAdapter(list[Label])


@dataclass(frozen=True)
class Finding:
    page: str
    device: str
    severity: str
    title: str
    detail: str
    fix: str
    source: str = "check"
    browser: str = "chromium"
    viewport: str = ""
    element: str = ""
    steps: str = ""

    def __post_init__(self):
        for field in ("page", "title", "detail", "fix", "element", "steps"):
            object.__setattr__(self, field, sanitize_url(getattr(self, field)))

    @property
    def id(self) -> str:
        """The same problem on the same page has the same id on any device, browser or run."""
        key = "|".join((self.page, self.title, self.detail, self.source))
        return hashlib.sha1(key.encode()).hexdigest()[:12]


@dataclass
class Usage:
    """What the AI pass used: tokens, and the cost OpenRouter reported for them."""

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def _merged(findings: list[Finding]) -> list[tuple[Finding, list[str], list[str]]]:
    """Merge findings that differ only by device or browser."""
    groups: dict[tuple, tuple[Finding, list[str], list[str]]] = {}
    for f in findings:
        key = (f.id, f.severity)
        if key not in groups:
            groups[key] = (f, [], [])
        if f.device not in groups[key][1]:
            groups[key][1].append(f.device)
        if f.browser not in groups[key][2]:
            groups[key][2].append(f.browser)
    order = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(groups.values(), key=lambda g: (order[g[0].severity], g[0].page))


def render(
    name: str,
    findings: list[Finding],
    base_url: str,
    started: datetime,
    summaries: dict[str, str],
    skipped: list[str],
    errors: list[str] | None = None,
    seconds: float | None = None,
    usage: Usage | None = None,
    labels: list[dict[str, str]] | None = None,
) -> str:
    """Return the report as Markdown, most severe first."""
    merged = _merged(findings)
    browsers = sorted({f.browser for f in findings})
    counts = {s: sum(1 for f, _, _ in merged if f.severity == s) for s in SEVERITIES}
    lines = [
        f"# {name}: UI test report",
        "",
        f"Site: {base_url}  ",
        f"Run: {started:%Y-%m-%d %H:%M}  ",
        f"Found: {counts['high']} high, {counts['medium']} medium, {counts['low']} low",
    ]
    if seconds is not None:
        lines[-1] += "  "
        cost = f", AI cost ${usage.cost_usd:.4f}" if usage and usage.cost_usd else ""
        lines.append(f"Took: {seconds:.0f} seconds{cost}")
    lines.append("")
    if summaries:
        lines += ["## Pages", ""]
        lines += [f"- **{page}**: {text}" for page, text in summaries.items()]
        lines.append("")
    if labels:
        lines += ["## Your buttons", ""]
        for r in labels:
            happened = f" What happened: {r['happened']}" if r["happened"] else ""
            lines.append(
                f'- **{LABEL_STATUS[r["status"]]}**: "{r["name"]}" on {r["device"]}. '
                f"Expected: {r['expected']}.{happened} {r['note']}"
            )
        lines.append("")
    for severity in SEVERITIES:
        group = [(f, d, b) for f, d, b in merged if f.severity == severity]
        if not group:
            continue
        lines += [f"## {severity.capitalize()}", ""]
        for f, devices, in_browsers in group:
            who = "agent" if f.source == "agent" else "automatic check"
            where = f" in {', '.join(in_browsers)}" if len(browsers) > 1 else ""
            lines += [
                f"### {f.title}",
                "",
                f"Page `{f.page}` on {', '.join(devices)}{where} ({who})",
                "",
                f.detail,
                "",
                f"**Fix:** {f.fix}",
                "",
            ]
    if not merged:
        lines += ["No problems found.", ""]
    if skipped or errors:
        lines += ["## Not tested", ""]
        lines += [f"- {s}" for s in skipped + (errors or [])]
        lines.append("")
    return "\n".join(lines)
