"""Findings and the Markdown report."""

from dataclasses import dataclass
from datetime import datetime

SEVERITIES = ("high", "medium", "low")


@dataclass(frozen=True)
class Finding:
    page: str
    device: str
    severity: str
    title: str
    detail: str
    fix: str
    source: str = "check"


def _merged(findings: list[Finding]) -> list[tuple[Finding, list[str]]]:
    """Merge findings that differ only by device."""
    groups: dict[tuple, tuple[Finding, list[str]]] = {}
    for f in findings:
        key = (f.page, f.severity, f.title, f.detail, f.fix, f.source)
        if key not in groups:
            groups[key] = (f, [])
        if f.device not in groups[key][1]:
            groups[key][1].append(f.device)
    order = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(groups.values(), key=lambda g: (order[g[0].severity], g[0].page))


def render(
    name: str,
    findings: list[Finding],
    base_url: str,
    started: datetime,
    summaries: dict[str, str],
    skipped: list[str],
) -> str:
    """Return the report as Markdown, most severe first."""
    merged = _merged(findings)
    counts = {s: sum(1 for f, _ in merged if f.severity == s) for s in SEVERITIES}
    lines = [
        f"# {name}: UI test report",
        "",
        f"Site: {base_url}  ",
        f"Run: {started:%Y-%m-%d %H:%M}  ",
        f"Found: {counts['high']} high, {counts['medium']} medium, {counts['low']} low",
        "",
    ]
    if summaries:
        lines += ["## Pages", ""]
        lines += [f"- **{page}**: {text}" for page, text in summaries.items()]
        lines.append("")
    for severity in SEVERITIES:
        group = [(f, d) for f, d in merged if f.severity == severity]
        if not group:
            continue
        lines += [f"## {severity.capitalize()}", ""]
        for f, devices in group:
            who = "agent" if f.source == "agent" else "automatic check"
            lines += [
                f"### {f.title}",
                "",
                f"Page `{f.page}` on {', '.join(devices)} ({who})",
                "",
                f.detail,
                "",
                f"**Fix:** {f.fix}",
                "",
            ]
    if not merged:
        lines += ["No problems found.", ""]
    if skipped:
        lines += ["## Not tested", ""]
        lines += [f"- {s}" for s in skipped]
        lines.append("")
    return "\n".join(lines)
