# Requirements-based DVT test plan

Scope: disposable QEMU controller on a dedicated Linux guest. Entry criteria: dependencies
installed, serial/model/PCI identity and namespace safety checks pass, no concurrent workload.
Exit criteria: selected required cases pass; unsupported features explicitly skip with a
reason; failures and fixture errors retain logs and count against successful execution.

The matrix at `requirements/traceability.csv` defines requirement IDs, test case family IDs,
expected results and source mapping. The unique pytest node ID (including parameter values)
is the executed test case identifier. `summary.json` preserves actual status, duration,
failure details and links each family to all matching cases. Uncollected and skipped cases
do not establish executed coverage. Per-command evidence is under the pytest function name;
HTML/pytest JSON retain full case IDs.

Run normal suites first; then reset alone. Run recovery from the host in prepare and verify
phases around QEMU termination. Do not run multiple tests against one namespace concurrently.
Each write test initializes its own deterministic data and verifies immediately; the last-LBA
case deliberately covers the final block. Unit tests reject unsupported alignment and range
inputs before command execution. No erase or format is needed for cleanup: stop QEMU and
remove the dedicated `.vm/namespace.raw` only when a fresh namespace is desired.

Review failures by inspecting setup/call/teardown phase, command argv, return code, stdout,
stderr and raw binary bytes. Distinguish unsupported controller status from missing tools,
permission errors, malformed data and actual assertion failures. No automatic write retries
are performed. Recovery retries identity and safety discovery only, bounded by configuration.

Portfolio interpretation: this demonstrates requirements-based DVT organization and failure
analysis. It is not professional enterprise firmware validation experience or certification.
