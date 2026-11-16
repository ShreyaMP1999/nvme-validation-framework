"""Normalize pytest phase outcomes; fixture errors must not count as passes."""

import csv
import io
import json
from collections import Counter
from pathlib import Path


def normalize(report: dict) -> dict:
    tests = []
    for test in report.get("tests", []):
        outcome = test.get("outcome", "error")
        if any(test.get(p, {}).get("outcome") == "failed" for p in ["setup", "teardown"]):
            outcome = "error"
        tests.append(
            {
                "test": test["nodeid"],
                "status": outcome,
                "duration": sum(
                    test.get(p, {}).get("duration", 0) for p in ["setup", "call", "teardown"]
                ),
                "details": "\n".join(
                    str(test.get(p, {}).get("longrepr", "")) for p in ["setup", "call", "teardown"]
                ).strip(),
            }
        )
    counts = Counter(t["status"] for t in tests)
    return {
        "created": report.get("created"),
        "tests": tests,
        "counts": dict(counts),
        "total": len(tests),
        "pass_rate": counts["passed"] / len(tests) * 100 if tests else 0,
    }


def traceability(summary: dict, matrix: Path) -> list[dict]:
    rows = []
    for requirement in csv.DictReader(io.StringIO(matrix.read_text())):
        matches = [
            t for t in summary["tests"] if t["test"].split("::")[0] == requirement["test_file"]
        ]
        executed = [t for t in matches if t["status"] != "skipped"]
        rows.append(
            {
                **requirement,
                "collected": len(matches),
                "executed": len(executed),
                "passed": sum(t["status"] == "passed" for t in matches),
                "statuses": dict(Counter(t["status"] for t in matches)),
                "results": matches,
            }
        )
    return rows


def generate(source: Path, matrix: Path) -> dict:
    summary = normalize(json.loads(source.read_text()))
    summary["requirements"] = traceability(summary, matrix)
    (source.parent / "summary.json").write_text(json.dumps(summary, indent=2))
    rows = ["| Test case | Actual result | Seconds |", "|---|---|---:|"]
    rows += [f"| {t['test']} | {t['status']} | {t['duration']:.3f} |" for t in summary["tests"]]
    (source.parent / "summary.md").write_text("\n".join(rows) + "\n")
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--matrix", type=Path, default=Path("requirements/traceability.csv"))
    args = parser.parse_args()
    generate(args.report, args.matrix)
