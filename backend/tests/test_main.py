import json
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
    assert not runs[0]["incomplete"]


def test_a_run_with_errors_is_incomplete(reports):
    path = reports / "snap" / "run2" / "report.json"
    data = json.loads(path.read_text())
    path.write_text(json.dumps(data | {"errors": ["webkit: couldn't start"]}))
    assert [r["incomplete"] for r in client.get("/api/runs").json()] == [True, False]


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


BUTTON = {"kind": "link", "name": "Buy →", "nth": 0}
LABEL = {**BUTTON, "page": "/", "device": "phone", "expected": "Open the shop"}


@pytest.fixture
def recheck(reports, monkeypatch):
    """A run with one dead button, and a stand-in for the process that rechecks it."""
    path = reports / "snap" / "run2" / "report.json"
    data = json.loads(path.read_text())
    dead = {
        **BROKEN,
        "device": "phone",
        "title": '"Buy →" does nothing when clicked',
        "detail": "Nothing.",
    }
    data["findings"].append(dead)
    data["buttons"] = [{"page": "/", "device": "phone", "buttons": [{**BUTTON, "status": "dead"}]}]
    path.write_text(json.dumps(data))
    state = {"status": "issue", "error": "", "slow": "", "args": []}

    def fake_run(args, **kwargs):
        state["args"] = args
        if state["slow"]:
            raise subprocess.TimeoutExpired(args, 1)
        issue = state["status"] == "issue"
        finding = {**TYPO, "id": "abc", "device": "phone", "title": "Wrong"}
        label = {**json.loads(args[4]), "status": state["status"]}
        Path(args[5]).write_text(
            json.dumps(
                {
                    "label": {**label, "finding_id": "abc" if issue else ""},
                    "findings": [finding] if issue else [],
                    "usage": {"input_tokens": 100, "output_tokens": 20, "cost_usd": 0.001},
                }
            )
        )
        return subprocess.CompletedProcess(args, bool(state["error"]), "", state["error"])

    monkeypatch.setattr(main.subprocess, "run", fake_run)
    return state


def test_recheck_a_button(recheck):
    url = "/api/runs/snap/run2/labels"
    data = client.post(url, json=LABEL).json()
    assert recheck["args"][3] == "http://x"
    assert recheck["args"][4].isascii()
    assert recheck["args"][-2:] == ["--browser", "chromium"]
    assert [r["status"] for r in data["labels"]] == ["issue"]
    titles = [f["title"] for f in data["findings"]]
    assert "Wrong" in titles
    assert '"Buy →" does nothing when clicked' not in titles
    assert next(f for f in data["findings"] if f["title"] == "Wrong")["fix_prompt"]
    assert data["tokens"] == {"input": 100, "output": 20}

    # Fixed since: the new result takes the place of the old one and its finding.
    recheck["status"] = "pass"
    data = client.post(url, json=LABEL).json()
    assert [r["status"] for r in data["labels"]] == ["pass"]
    assert "Wrong" not in [f["title"] for f in data["findings"]]
    assert data["estimated_cost_usd"] == 0.002


def test_a_recheck_that_cannot_run(recheck):
    url = "/api/runs/snap/run2/labels"
    assert client.post(url, json={**LABEL, "page": "http://other"}).status_code == 404
    assert client.post(url, json={**LABEL, "expected": ""}).status_code == 422
    assert client.post("/api/runs/snap/run1/labels", json=LABEL).status_code == 404
    recheck["error"] = "Traceback\nnet::ERR_NAME_NOT_RESOLVED"
    response = client.post(url, json=LABEL)
    assert (response.status_code, response.json()["detail"]) == (502, recheck["error"])
    recheck["slow"] = "yes"
    assert client.post(url, json=LABEL).status_code == 504
