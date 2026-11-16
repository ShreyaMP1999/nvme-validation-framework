# Execution and verification record

Executed on November 15, 2026 (America/Los_Angeles; report timestamps are UTC November 16).

| Layer | Observed result |
|---|---|
| Host | macOS arm64, Python 3.13.2, QEMU 10.0.2 |
| Guest | Ubuntu 24.04.5 LTS amd64, Python 3.12.3, nvme-cli 2.8, libnvme 1.8 |
| Local unit / mocked infrastructure | **42 passed**, including dashboard state tests |
| Default local full collection | **42 passed, 17 skipped**; device access deliberately disabled |
| Normal emulator suites | **15 passed**: admin, I/O, health, OCP and virtual PCIe |
| Isolated controller reset | **1 passed**; ready/Identify/SMART checked after reset |
| Software interruption prepare | **1 passed**; checkpoint write and Flush completed |
| Software interruption verify | **1 passed**; checkpoint bytes matched after QMP quit/restart |
| Ruff lint and formatting | Passed |
| Bash syntax / Python compilation | Passed |
| Dashboard | AppTest checked empty, malformed and populated reports; actual saved-result metrics inspected; live `/_stcore/health` returned `ok` |

The guest does not install optional Streamlit, so pytest may report a module-level skip
for dashboard test collection during marker-selected reset/recovery invocations. This is
not an unsupported NVMe feature. The 15 normal emulator cases had no unsupported skips.

Full HTML, pytest JSON, controller/SMART/PCIe snapshots and command evidence were
generated locally under `reports/`. Raw execution artifacts remain local because they
can contain private paths and environment metadata; they are not committed to GitHub.
GitHub CI is configured separately; this record does not assert a successful remote CI run.

Initial emulator attempts exposed and helped fix three real compatibility issues:
Ubuntu's native NVMe multipath sysfs layout; nvme-cli 2.8 JSON field/status presentation;
and the interpretation of Identify NN as the namespace identifier limit rather than the
number of currently attached namespaces. Failed attempts remain in local report history;
examples select the final successful runs, not invented or edited passing statuses.

Limitations: no physical SSD, electrical PCIe testing, hardware persistence/PLP validation,
throughput benchmark, full NVMe/OCP conformance, native ARM guest, or Windows execution
was performed. GitHub's Ubuntu QEMU may lack OCP; launcher capability detection omits the
option in that case and the C0h suite skips only on explicit unsupported controller status.

Reproduce from a clean clone using the README. Run normal suites, reset, and interruption
separately; inspect the actual outcomes before claiming validation on another environment.
