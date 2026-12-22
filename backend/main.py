"""The backend: serves the agent's reports to the dashboard, and starts new runs."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from agent.fix_prompt import batch_prompt, fix_prompt, grouped
from agent.report import LABELS, MAX_LABELS, Finding, Label

ROOT = Path(__file__).parent.parent
REPORTS = Path(os.getenv("REPORTS_DIR", ROOT / "reports"))
PAGE_MAPS = Path(tempfile.gettempdir()) / "ui-testing-agent-page-maps"
KEPT_PAGE_MAPS = 5
CAPTURE_SECONDS = 120
Name = Annotated[str, PathParam(pattern=r"^[\w.-]+$")]

app = FastAPI(title="UI testing agent")


class Job:
    """A test run started from the dashboard, running as `uv run -m agent` would."""

    def __init__(self, args: list[str]):
        handle, name = tempfile.mkstemp(suffix=".log")
        os.close(handle)
        self.log = Path(name)
        env = {**os.environ, "REPORTS_DIR": str(REPORTS)}
        with self.log.open("w") as out:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "agent", *args],
                cwd=ROOT,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
            )

    def status(self) -> dict[str, Any]:
        code = self.process.poll()
        if code is None:
            return {"status": "running"}
        lines = self.log.read_text().strip().splitlines()
        if code == 0 and lines and lines[-1].startswith("Report: "):
            report = Path(lines[-1].removeprefix("Report: "))
            return {"status": "done", "run": f"{report.parent.parent.name}/{report.parent.name}"}
        return {"status": "failed", "output": "\n".join(lines[-15:])}


jobs: dict[str, Job] = {}


Url = Annotated[str, Field(pattern=r"^https?://[^\s/]+")]


class NewPageMap(BaseModel):
    url: Url


class NewRun(BaseModel):
    url: Url
    browser: Literal["chromium", "firefox", "webkit", "all"] = "chromium"
    checks_only: bool = False
    labels: list[Label] = Field(default=[], max_length=MAX_LABELS)


def _path(site: str, run: str) -> Path:
    path = REPORTS / site / run / "report.json"
    if not path.is_file():
        raise HTTPException(404, "No such run")
    return path


def _read(site: str, run: str) -> dict[str, Any]:
    data = json.loads(_path(site, run).read_text())
    for f in data["findings"]:
        if "id" not in f:
            f["id"] = Finding(**f).id
    data.setdefault("dismissed_finding_ids", [])
    data.setdefault("labels", [])
    return data


def _findings(data: dict[str, Any]) -> list[tuple[str, Finding]]:
    """A run's findings with their saved ids. Reports from before a field existed load with
    its default."""
    return [
        (f["id"], Finding(**{k: v for k, v in f.items() if k != "id"})) for f in data["findings"]
    ]


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/runs", operation_id="list_runs")
def list_runs() -> list[dict[str, Any]]:
    """List every test run, newest first, with its count of findings by severity. A finding
    seen on several devices or browsers counts once, and dismissed ones are left out."""
    runs = []
    for path in REPORTS.glob("*/*/report.json"):
        data = _read(path.parent.parent.name, path.parent.name)
        counted: dict[str, set[str]] = {s: set() for s in ("high", "medium", "low")}
        for finding in data["findings"]:
            if finding["id"] not in data["dismissed_finding_ids"]:
                counted[finding["severity"]].add(finding["id"])
        counts = {s: len(ids) for s, ids in counted.items()}
        runs.append(
            {
                "id": f"{path.parent.parent.name}/{path.parent.name}",
                "site": data["site"],
                "url": data["url"],
                "started": data["started"],
                "counts": counts,
            }
        )
    return sorted(runs, key=lambda r: r["started"], reverse=True)


@app.post("/api/runs", operation_id="start_run", status_code=202)
def start_run(new: NewRun) -> dict[str, str]:
    """Start testing a URL, using the site's config if one has the same address."""
    args = [new.url, "--browser", new.browser]
    if new.checks_only:
        args.append("--checks-only")
    if new.labels:
        args += ["--labels", LABELS.dump_json(new.labels, ensure_ascii=True).decode()]
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = Job(args)
    return {"job_id": job_id}


@app.post("/api/page-maps", operation_id="create_page_map")
def create_page_map(new: NewPageMap) -> dict[str, Any]:
    """Picture a page on desktop and phone and list its buttons, to label them for a run. The
    pictures are temporary: only the last few are kept."""
    map_id = uuid.uuid4().hex[:12]
    folder = PAGE_MAPS / map_id
    folder.mkdir(parents=True)
    # A separate process, as Playwright can't start a browser from uvicorn's loop on Windows.
    try:
        done = subprocess.run(
            [sys.executable, "-m", "agent.labels", new.url, str(folder)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=CAPTURE_SECONDS,
        )
    except subprocess.TimeoutExpired as e:
        raise HTTPException(504, "The page took too long to open.") from e
    if done.returncode:
        raise HTTPException(502, "\n".join(done.stderr.strip().splitlines()[-5:]))
    for old in sorted(PAGE_MAPS.iterdir(), key=lambda p: p.stat().st_mtime)[:-KEPT_PAGE_MAPS]:
        shutil.rmtree(old)
    return {"id": map_id, "devices": json.loads((folder / "page_map.json").read_text())}


@app.get("/api/page-maps/{map_id}/{device}", operation_id="get_page_picture")
def get_page_picture(map_id: Name, device: Literal["desktop", "phone"]) -> FileResponse:
    """Get the picture of a page that was captured to label its buttons."""
    path = PAGE_MAPS / map_id / f"{device}.jpg"
    if not path.is_file():
        raise HTTPException(404, "No such picture")
    return FileResponse(path)


@app.get("/api/jobs/{job_id}", operation_id="get_job")
def get_job(job_id: Name) -> dict[str, Any]:
    """Get whether a run started from the dashboard is running, done or failed."""
    if job_id not in jobs:
        raise HTTPException(404, "No such job")
    return jobs[job_id].status()


@app.get("/api/runs/{site}/{run}", operation_id="get_run")
def get_run(site: Name, run: Name) -> dict[str, Any]:
    """Get one run: its findings, page summaries and screenshots, and which findings are new
    since the site's previous run (null for its first run)."""
    data = _read(site, run)
    earlier = sorted(p.parent.name for p in (REPORTS / site).glob("*/report.json"))
    earlier = [r for r in earlier if r < run]
    data["new_finding_ids"] = None
    if earlier:
        before = {f["id"] for f in _read(site, earlier[-1])["findings"]}
        data["new_finding_ids"] = sorted({f["id"] for f in data["findings"]} - before)
    prompts = {id: fix_prompt(group, data["url"]) for id, group in grouped(_findings(data)).items()}
    for f in data["findings"]:
        f["fix_prompt"] = prompts[f["id"]]
    return data


@app.get(
    "/api/runs/{site}/{run}/fix-prompt",
    operation_id="get_fix_prompt",
    response_class=PlainTextResponse,
)
def get_fix_prompt(
    site: Name, run: Name, severity: Literal["high", "medium", "low"] = "high"
) -> PlainTextResponse:
    """Get every problem of one severity in a run that hasn't been dismissed, as one prompt for
    an AI coding tool. Empty when there are none."""
    data = _read(site, run)
    text = batch_prompt(
        _findings(data),
        data["url"],
        data["site"],
        data["started"],
        data["dismissed_finding_ids"],
        severity,
    )
    return PlainTextResponse(text, media_type="text/markdown; charset=utf-8")


def _set_dismissed(site: str, run: str, finding_id: str, dismissed: bool) -> list[str]:
    data = _read(site, run)
    if finding_id not in {f["id"] for f in data["findings"]}:
        raise HTTPException(404, "No such finding")
    ids = set(data["dismissed_finding_ids"])
    ids = ids | {finding_id} if dismissed else ids - {finding_id}
    data["dismissed_finding_ids"] = sorted(ids)
    _path(site, run).write_text(json.dumps(data, indent=2))
    return data["dismissed_finding_ids"]


@app.post("/api/runs/{site}/{run}/findings/{finding_id}/dismiss", operation_id="dismiss_finding")
def dismiss_finding(site: Name, run: Name, finding_id: Name) -> list[str]:
    """Mark a finding as a false positive. Returns the run's dismissed finding ids."""
    return _set_dismissed(site, run, finding_id, True)


@app.post("/api/runs/{site}/{run}/findings/{finding_id}/restore", operation_id="restore_finding")
def restore_finding(site: Name, run: Name, finding_id: Name) -> list[str]:
    """Undo a dismissal. Returns the run's dismissed finding ids."""
    return _set_dismissed(site, run, finding_id, False)


@app.get("/api/runs/{site}/{run}/screenshots/{name}", operation_id="get_screenshot")
def get_screenshot(site: Name, run: Name, name: Name) -> FileResponse:
    """Get one of a run's screenshots."""
    path = REPORTS / site / run / "screenshots" / name
    if not path.is_file():
        raise HTTPException(404, "No such screenshot")
    return FileResponse(path)
