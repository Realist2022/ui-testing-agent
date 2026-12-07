import json

import pytest
from fastapi.testclient import TestClient

from backend import main

client = TestClient(main.app)


@pytest.fixture
def reports(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "REPORTS", tmp_path)
    for run, started in (("run1", "2026-01-01T10:00:00"), ("run2", "2026-01-02T10:00:00")):
        folder = tmp_path / "snap" / run
        (folder / "screenshots").mkdir(parents=True)
        (folder / "screenshots" / "home-phone.png").write_bytes(b"png")
        finding = {"severity": "high", "title": "Broken links"}
        data = {"site": "Snap", "url": "http://x", "started": started, "findings": [finding]}
        (folder / "report.json").write_text(json.dumps(data))
    return tmp_path


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_runs(reports):
    runs = client.get("/api/runs").json()
    assert [r["id"] for r in runs] == ["snap/run2", "snap/run1"]
    assert runs[0]["counts"] == {"high": 1, "medium": 0, "low": 0}


def test_get_run(reports):
    assert client.get("/api/runs/snap/run1").json()["site"] == "Snap"
    assert client.get("/api/runs/snap/nope").status_code == 404


def test_get_screenshot(reports):
    assert client.get("/api/runs/snap/run1/screenshots/home-phone.png").content == b"png"
    assert client.get("/api/runs/snap/run1/screenshots/nope.png").status_code == 404
    assert client.get("/api/runs/snap/run1/screenshots/..%2Freport.json").status_code == 404
