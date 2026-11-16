#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
run="reports/$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p "$run"
status=0
python -m pytest "$@" --evidence "$run" --html="$run/report.html" --self-contained-html   --json-report --json-report-file="$run/results.json" || status=$?
if [[ -f "$run/results.json" ]]; then
  python -m src.report_generator "$run/results.json"
fi
exit "$status"
