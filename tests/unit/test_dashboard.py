"""Dashboard states with explicit synthetic report fixtures, never device results."""

import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

APP = Path("src/dashboard.py").resolve()
MATRIX = Path("requirements/traceability.csv").resolve()


def test_dashboard_empty(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not list(app.exception)
    assert "No execution reports" in app.info[0].value


def test_dashboard_counts_and_malformed_report(tmp_path, monkeypatch):
    (tmp_path / "reports/run").mkdir(parents=True)
    (tmp_path / "requirements").mkdir()
    shutil.copy(MATRIX, tmp_path / "requirements/traceability.csv")
    result = tmp_path / "reports/run/results.json"
    result.write_text(
        json.dumps(
            {
                "tests": [
                    {"nodeid": "synthetic::pass", "outcome": "passed"},
                    {"nodeid": "synthetic::skip", "outcome": "skipped"},
                    {
                        "nodeid": "synthetic::error",
                        "outcome": "failed",
                        "setup": {"outcome": "failed", "longrepr": "synthetic setup failure"},
                    },
                ]
            }
        )
    )
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not list(app.exception)
    assert {m.label: m.value for m in app.metric} == {
        "Total": "3",
        "Passed": "1",
        "Failed": "0",
        "Skipped": "1",
        "Error": "1",
        "Pass Rate": "33.3%",
    }
    result.write_text("{broken")
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not list(app.exception)
    assert "Cannot read report" in app.error[0].value
