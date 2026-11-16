"""Optional, read-only dashboard populated exclusively by saved pytest reports."""

import json
from pathlib import Path

import plotly.express as px
import streamlit as st

from src.report_generator import normalize, traceability

st.set_page_config(page_title="NVMe Validation", layout="wide")
st.title("NVMe validation · engineering results")
root = Path("reports")
files = sorted(root.glob("**/results.json"), key=lambda p: p.stat().st_mtime, reverse=True)
if not files:
    st.info("No execution reports yet. Run pytest with --json-report first.")
    st.stop()
selected = Path(st.selectbox("Execution", [str(p) for p in files]))
try:
    report = json.loads(selected.read_text())
    summary = normalize(report)
except (OSError, ValueError, KeyError, TypeError) as exc:
    st.error(f"Cannot read report: {exc}")
    st.stop()
columns = st.columns(6)
for col, key in zip(
    columns, ["total", "passed", "failed", "skipped", "error", "pass_rate"], strict=True
):
    value = summary.get(key, summary["counts"].get(key, 0))
    col.metric(key.replace("_", " ").title(), f"{value:.1f}%" if key == "pass_rate" else value)
st.caption(
    "Pass rate includes skipped tests in the denominator. "
    "Local unit and emulator runs are separate."
)
if summary["counts"]:
    st.plotly_chart(
        px.bar(
            x=list(summary["counts"]),
            y=list(summary["counts"].values()),
            labels={"x": "Result", "y": "Tests"},
        ),
        width="stretch",
    )
st.dataframe(summary["tests"], width="stretch")
coverage = traceability(summary, Path("requirements/traceability.csv"))
st.subheader("Requirement execution coverage")
st.dataframe(
    [{k: v for k, v in row.items() if k not in ["results", "statuses"]} for row in coverage],
    width="stretch",
)
categories = {}
for t in summary["tests"]:
    category = t["test"].split("::")[0].split("/")[-1].removeprefix("test_").removesuffix(".py")
    categories[category] = categories.get(category, 0) + 1
st.plotly_chart(
    px.bar(
        x=list(categories),
        y=list(categories.values()),
        labels={"x": "Category", "y": "Collected tests"},
    ),
    width="stretch",
)
history = []
for file in files:
    try:
        s = normalize(json.loads(file.read_text()))
        history.append(
            {"run": str(file.parent), "created": s["created"], "pass_rate": s["pass_rate"]}
        )
    except (OSError, ValueError, KeyError, TypeError):
        continue
st.subheader("Execution history")
st.dataframe(history, width="stretch")
for filename, title in [
    ("controller.json", "Controller"),
    ("smart.json", "SMART / health"),
    ("pcie.json", "Virtual PCIe"),
    ("recovery.json", "Reset recovery"),
]:
    path = selected.parent / filename
    if path.exists():
        with st.expander(title):
            try:
                st.json(json.loads(path.read_text()))
            except (OSError, ValueError) as exc:
                st.error(str(exc))
with st.expander("Failure details and command evidence"):
    for t in summary["tests"]:
        if t["status"] in ["failed", "error"]:
            st.code(t["test"] + "\n" + t["details"])
    evidence = sorted((selected.parent / "evidence").glob("**/*.json"))
    if evidence:
        path = Path(st.selectbox("Command record", [str(p) for p in evidence]))
        st.code(path.read_text(), language="json")
st.download_button("Download JSON results", selected.read_bytes(), "results.json")
html = selected.parent / "report.html"
if html.exists():
    st.download_button("Download HTML report", html.read_bytes(), "report.html", "text/html")
