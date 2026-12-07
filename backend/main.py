"""The backend: serves the agent's reports to the dashboard."""

import json
import os
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException
from fastapi import Path as PathParam
from fastapi.responses import FileResponse

REPORTS = Path(os.getenv("REPORTS_DIR", Path(__file__).parent.parent / "reports"))
Name = Annotated[str, PathParam(pattern=r"^[\w.-]+$")]

app = FastAPI(title="UI testing agent")


def _read(site: str, run: str) -> dict[str, Any]:
    path = REPORTS / site / run / "report.json"
    if not path.is_file():
        raise HTTPException(404, "No such run")
    return json.loads(path.read_text())


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/runs", operation_id="list_runs")
def list_runs() -> list[dict[str, Any]]:
    """List every test run, newest first, with its count of findings by severity."""
    runs = []
    for path in REPORTS.glob("*/*/report.json"):
        data = json.loads(path.read_text())
        counts = {s: 0 for s in ("high", "medium", "low")}
        for finding in data["findings"]:
            counts[finding["severity"]] += 1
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


@app.get("/api/runs/{site}/{run}", operation_id="get_run")
def get_run(site: Name, run: Name) -> dict[str, Any]:
    """Get one run: its findings, page summaries and screenshots."""
    return _read(site, run)


@app.get("/api/runs/{site}/{run}/screenshots/{name}", operation_id="get_screenshot")
def get_screenshot(site: Name, run: Name, name: Name) -> FileResponse:
    """Get one of a run's screenshots."""
    path = REPORTS / site / run / "screenshots" / name
    if not path.is_file():
        raise HTTPException(404, "No such screenshot")
    return FileResponse(path)
