import json

from agent import evals
from agent.report import Finding


def test_score():
    planted = json.loads((evals.ROOT / "data" / "evals" / "planted_issues.json").read_text())
    findings = [
        Finding("/", "desktop", "low", "Typo", "It says recieve.", "Fix it.", source="agent"),
        Finding("/", "desktop", "low", "Copyright 2019", "Old year.", "Update it."),
    ]
    assert [found for _, found in evals.score(planted, findings)] == [True, False, False, False]
