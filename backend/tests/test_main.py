import json
import os
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient

from backend import main

client = TestClient(main.app)

BROKEN = {
    "page": "/",
    "device": "desktop",
    "severity": "high",
    "title": "Broken links",
    "detail": "- `/terms`",
    "fix": "Fix them.",
    "source": "check",
}
TYPO = {**BROKEN, "severity": "low", "title": "Typo", "source": "agent"}


@pytest.fixture
def reports(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "REPORTS", tmp_path)
    runs = (
        ("run1", "2026-01-01T10:00:00", [BROKEN]),
        ("run2", "2026-01-02T10:00:00", [BROKEN, {**BROKEN, "device": "phone"}, TYPO]),
    )
    for run, started, findings in runs:
        folder = tmp_path / "snap" / run
        (folder / "screenshots").mkdir(parents=True)
        (folder / "screenshots" / "home-phone.png").write_bytes(b"png")
        data = {"site": "Snap", "url": "http://x", "started": started, "findings": findings}
        (folder / "report.json").write_text(json.dumps(data))
    return tmp_path


def finding_id(data, title):
    return next(f["id"] for f in data["findings"] if f["title"] == title)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_runs(reports):
    runs = client.get("/api/runs").json()
    assert [r["id"] for r in runs] == ["snap/run2", "snap/run1"]
    assert runs[0]["counts"] == {"high": 1, "medium": 0, "low": 1}


def test_get_run(reports):
    first = client.get("/api/runs/snap/run1").json()
    assert first["site"] == "Snap"
    assert first["new_finding_ids"] is None
    assert first["dismissed_finding_ids"] == []
    second = client.get("/api/runs/snap/run2").json()
    assert second["new_finding_ids"] == [finding_id(second, "Typo")]
    assert client.get("/api/runs/snap/nope").status_code == 404


def test_get_screenshot(reports):
    assert client.get("/api/runs/snap/run1/screenshots/home-phone.png").content == b"png"
    assert client.get("/api/runs/snap/run1/screenshots/nope.png").status_code == 404


def test_dismiss_and_restore(reports):
    typo = finding_id(client.get("/api/runs/snap/run2").json(), "Typo")
    url = f"/api/runs/snap/run2/findings/{typo}"
    assert client.post(f"{url}/dismiss").json() == [typo]
    stored = json.loads((reports / "snap" / "run2" / "report.json").read_text())
    assert stored["dismissed_finding_ids"] == [typo]
    assert client.get("/api/runs").json()[0]["counts"]["low"] == 0
    assert client.post(f"{url}/restore").json() == []
    assert client.post("/api/runs/snap/run2/findings/nope/dismiss").status_code == 404


class FakeProcess:
    def __init__(self, args, stdout, **kwargs):
        self.args = args
        self.out = stdout
        self.code: int | None = None

    def poll(self):
        return self.code


def test_start_a_run_and_follow_it(reports, monkeypatch):
    monkeypatch.setattr(main.subprocess, "Popen", FakeProcess)
    body = {"url": "http://localhost:3000", "browser": "all", "checks_only": True}
    response = client.post("/api/runs", json=body)
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    job = main.jobs[job_id]
    process = cast(FakeProcess, job.process)
    assert process.args == [
        sys.executable,
        "-m",
        "agent",
        "http://localhost:3000",
        "--browser",
        "all",
        "--checks-only",
    ]
    assert client.get(f"/api/jobs/{job_id}").json() == {"status": "running"}

    job.log.write_text(f"Testing /\nReport: {reports}/localhost-3000/run9/report.md\n")
    process.code = 0
    assert client.get(f"/api/jobs/{job_id}").json() == {
        "status": "done",
        "run": "localhost-3000/run9",
    }

    job.log.write_text("Testing /\nTraceback: it broke\n")
    process.code = 1
    assert client.get(f"/api/jobs/{job_id}").json() == {
        "status": "failed",
        "output": "Testing /\nTraceback: it broke",
    }
    assert client.get("/api/jobs/nope").status_code == 404


def test_only_web_addresses_can_be_tested():
    assert client.post("/api/runs", json={"url": "file:///etc/passwd"}).status_code == 422
    assert client.post("/api/runs", json={"url": "http://x", "browser": "edge"}).status_code == 422


def test_fix_prompts_on_an_old_report(reports):
    data = client.get("/api/runs/snap/run2").json()
    first, phone, typo = data["findings"]
    assert first["fix_prompt"] == phone["fix_prompt"]
    assert first["fix_prompt"].startswith("# Fix: Broken links")
    assert "Seen on: desktop, phone in chromium" in first["fix_prompt"]
    assert "Found by: the AI agent" in typo["fix_prompt"]
    stored = json.loads((reports / "snap" / "run2" / "report.json").read_text())
    assert "fix_prompt" not in stored["findings"][0]


def test_batched_fix_prompt(reports):
    response = client.get("/api/runs/snap/run2/fix-prompt")
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.text.startswith("# Fix 1 high-severity problem on Snap")
    assert "## 1. Fix: Broken links" in response.text
    assert "Typo" not in response.text
    low = client.get("/api/runs/snap/run2/fix-prompt?severity=low").text
    assert "Typo" in low

    broken = finding_id(client.get("/api/runs/snap/run2").json(), "Broken links")
    client.post(f"/api/runs/snap/run2/findings/{broken}/dismiss")
    assert client.get("/api/runs/snap/run2/fix-prompt").text == ""
    client.post(f"/api/runs/snap/run2/findings/{broken}/restore")
    assert "Broken links" in client.get("/api/runs/snap/run2/fix-prompt").text

    assert client.get("/api/runs/snap/nope/fix-prompt").status_code == 404
    assert client.get("/api/runs/snap/run2/fix-prompt?severity=urgent").status_code == 422


LABEL = {
    "device": "phone",
    "kind": "link",
    "name": "Buy →",
    "nth": 0,
    "expected": "Open the shop",
}


def test_start_a_run_with_labels(monkeypatch):
    monkeypatch.setattr(main.subprocess, "Popen", FakeProcess)
    response = client.post("/api/runs", json={"url": "http://x", "labels": [LABEL]})
    process = cast(FakeProcess, main.jobs[response.json()["job_id"]].process)
    assert process.args[-2] == "--labels"
    assert process.args[-1].isascii()
    assert json.loads(process.args[-1]) == [LABEL]
    for wrong in ([LABEL] * 6, [{**LABEL, "expected": ""}], [{**LABEL, "expected": "x" * 201}]):
        assert (
            client.post("/api/runs", json={"url": "http://x", "labels": wrong}).status_code == 422
        )


def test_an_old_report_has_no_labels(reports):
    assert client.get("/api/runs/snap/run1").json()["labels"] == []


@pytest.fixture
def capture(tmp_path, monkeypatch):
    """Stands in for the capture process: writes its files, or fails with an error."""
    monkeypatch.setattr(main, "PAGE_MAPS", tmp_path)
    state: dict[str, str | bool] = {"error": "", "slow": False}

    def fake_run(args, **kwargs):
        if state["slow"]:
            raise subprocess.TimeoutExpired(args, 1)
        folder = Path(args[-1])
        (folder / "phone.jpg").write_bytes(b"jpg")
        (folder / "page_map.json").write_text('{"phone": {"buttons": []}}')
        return subprocess.CompletedProcess(args, bool(state["error"]), "", state["error"])

    monkeypatch.setattr(main.subprocess, "run", fake_run)
    return state


def test_page_maps(capture, tmp_path):
    for age in range(main.KEPT_PAGE_MAPS + 1):
        (tmp_path / f"old{age}").mkdir()
        os.utime(tmp_path / f"old{age}", (age, age))
    page_map = client.post("/api/page-maps", json={"url": "http://x"}).json()
    assert page_map["devices"] == {"phone": {"buttons": []}}
    assert client.get(f"/api/page-maps/{page_map['id']}/phone").content == b"jpg"
    assert client.get(f"/api/page-maps/{page_map['id']}/desktop").status_code == 404
    assert client.get(f"/api/page-maps/{page_map['id']}/page_map").status_code == 422
    kept = {p.name for p in tmp_path.iterdir()}
    assert kept == {"old2", "old3", "old4", "old5", page_map["id"]}


def test_a_page_that_cannot_be_captured(capture):
    capture["error"] = "Traceback\nnet::ERR_NAME_NOT_RESOLVED"
    response = client.post("/api/page-maps", json={"url": "http://x"})
    assert (response.status_code, response.json()["detail"]) == (502, capture["error"])
    capture["slow"] = True
    assert client.post("/api/page-maps", json={"url": "http://x"}).status_code == 504
    assert client.post("/api/page-maps", json={"url": "file:///etc/passwd"}).status_code == 422
