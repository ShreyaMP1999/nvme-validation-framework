import json
from pathlib import Path

from src.report_generator import generate, normalize, traceability


def test_fixture_and_teardown_failures_are_errors():
    summary = normalize(
        {
            "tests": [
                {
                    "nodeid": "a",
                    "outcome": "passed",
                    "call": {"outcome": "passed"},
                    "teardown": {"outcome": "failed", "longrepr": "cleanup broke"},
                },
                {"nodeid": "b", "outcome": "failed", "setup": {"outcome": "failed"}},
                {"nodeid": "c", "outcome": "skipped"},
                {"nodeid": "d", "outcome": "passed"},
            ]
        }
    )
    assert summary["counts"] == {"error": 2, "skipped": 1, "passed": 1}
    assert summary["pass_rate"] == 25
    assert "cleanup broke" in summary["tests"][0]["details"]


def test_empty_and_skipped_do_not_claim_coverage():
    assert normalize({})["pass_rate"] == 0
    report = normalize(
        {"tests": [{"nodeid": "tests/test_ocp_logs.py::test_x", "outcome": "skipped"}]}
    )
    rows = traceability(report, Path("requirements/traceability.csv"))
    ocp = next(r for r in rows if r["requirement_id"] == "OCP-001")
    assert ocp["executed"] == 0
    assert ocp["passed"] == 0


def test_generate_artifacts(tmp_path):
    source = tmp_path / "results.json"
    source.write_text(json.dumps({"tests": [{"nodeid": "a", "outcome": "failed"}]}))
    assert generate(source, Path("requirements/traceability.csv"))["total"] == 1
    assert (tmp_path / "summary.json").exists()
    assert "| a | failed |" in (tmp_path / "summary.md").read_text()
