# NVMe SSD Validation & Automation Framework

A Python / pytest portfolio framework for requirements-based validation of a disposable
QEMU NVMe controller. It executes `nvme-cli` in Linux, retains command evidence, and
separates unit, mocked-infrastructure, and emulator-backed results. No physical SSD,
API key, or paid service is required.

This is a portfolio implementation of requirements-based DVT, not a claim of professional
enterprise SSD firmware DVT experience. See [verification](docs/verification.md) for what
was actually executed in the authoring environment.

Verified locally: **42 unit/mocked tests passed**, **15 normal emulator tests passed**,
plus isolated reset and both software interruption phases. See the execution record for
versions, evidence and limits.

## Architecture

```text
Host (macOS / Linux / Windows WSL2)
  scripts/vm.py -> QEMU + Ubuntu 24.04 guest
                    ├── virtio OS disk (never tested)
                    └── 64 MiB raw NVMe namespace, serial NVMEVALIDATION01
Linux guest pytest -> device approval -> nvme-cli / sysfs / lspci
                    -> timestamped command evidence + HTML + JSON
Saved pytest JSON -> summary + requirement matrix -> optional Streamlit dashboard
```

The command runner uses argv lists, bounded timeouts, binary-safe evidence, and explicit
failure status. Device approval checks the direct namespace path, exact serial/model,
PCI vendor/device IDs, image size, mounts, swap and active block holders before access.
Tests recheck approval before writes and resets. Run only in the dedicated guest with no
other workload; checks cannot eliminate device substitution races on a hostile system.
Never edit the safety configuration to target a physical drive. Formatting, sanitize,
firmware download, host passthrough, and arbitrary raw-device configuration are absent.

## Install and run without a VM

Python 3.11+ and Git are required. The dashboard is optional.

```bash
git clone https://github.com/ShreyaMP1999/nvme-validation-framework.git
cd nvme-validation-framework
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev,dashboard]'
ruff check .
ruff format --check .
bash scripts/run.sh
```

Ordinary pytest never accesses NVMe devices. Emulator cases skip unless explicitly
requested; unit tests use synthetic fixtures and mocked sysfs, with a real subprocess
smoke test. A skip is never counted as a successful requirement execution.

## Start the disposable emulator

Install QEMU (`brew install qemu` on macOS). On Ubuntu install `qemu-system-x86`,
`qemu-utils`, and `cloud-image-utils`; `scripts/setup_linux.sh` also prepares dependencies.
The VM launcher uses Ubuntu 24.04 amd64 cloud images, cloud-init seed media and TCG.
It downloads a roughly 600 MiB image into ignored `.vm/`. First boot needs Internet
access for Ubuntu packages and PyPI. Allow up to 15 minutes on slower hosts.

```bash
python3 scripts/vm.py start
python3 scripts/vm.py wait
python3 scripts/vm.py deploy
ssh -i .vm/key -p 2222 -o UserKnownHostsFile=.vm/known_hosts ubuntu@127.0.0.1
```

`wait` pins the SSH host public key obtained through QEMU's local serial console.
Inside the guest:

```bash
cd ~/framework
source .venv/bin/activate
sudo env PATH="$PWD/.venv/bin:$PATH" bash scripts/run.sh --emulator \
  -m 'not reset and not recovery' --ignore=tests/unit
# Individual suites: -m admin, -m io, -m logs, -m ocp, or -m pcie
sudo env PATH="$PWD/.venv/bin:$PATH" bash scripts/run.sh --emulator -m admin
# Reset must run alone; do not use pytest-xdist or parallel device workloads.
sudo env PATH="$PWD/.venv/bin:$PATH" bash scripts/run.sh --emulator --isolated -m reset --ignore=tests/unit
exit
```

On the host, run software interruption separately and collect all artifacts:

```bash
bash scripts/interruption.sh
python3 scripts/vm.py collect
python3 scripts/vm.py stop
```

The interruption script writes a deterministic checkpoint, completes Flush, terminates
QEMU via QMP without a guest shutdown, restarts the same images, and verifies the bytes.
This observes the raw-file backend's behavior; QMP quit can drain backend I/O. It is not
a physical power cut, arbitrary in-flight-write corruption test, or capacitor-backed PLP
verification. Flush completion alone does not establish hardware persistence guarantees.

## Host compatibility

| Host | Setup |
|---|---|
| Linux x86_64 | Ubuntu guest via QEMU TCG; no `/dev/kvm` required |
| macOS Intel | Same x86 guest, `hdiutil` creates the cloud-init ISO |
| macOS Apple Silicon | Detected as arm64; x86 guest uses TCG translation, slower than native virtualization |
| Windows | Use Ubuntu under WSL2; install QEMU and cloud-image-utils there |

The framework runs Python on any supported host, but NVMe commands run only inside Linux.
Native aarch64 guests/HVF acceleration are future work; the launcher deliberately uses
one documented portable amd64 guest. It never attaches a real host SSD.

## Validation scope

| Area | Implemented checks | Limits |
|---|---|---|
| Admin | Identify Controller/Namespace, features, registers, invalid NSID | No full NVMe compliance claim |
| I/O | Deterministic write/read, first/middle/last LBA, Compare match/mismatch, Flush, invalid read range | Disposable bytes only; no performance claims |
| Health | SMART fields/types/limits, firmware slot, error log structure | QEMU error entries may remain zero; no real media diagnostics |
| OCP | Raw C0h 512-byte version 5 structure/GUID and backend read-counter relationship | Narrow QEMU profile, no complete OCP certification |
| Reset | Controller reset and bounded readiness/identity/health polling | Isolated guest test, no firmware fault injection |
| Recovery | Flushed checkpoint across emulator termination/restart | Software backend only, no enterprise PLP claim |
| PCIe | sysfs IDs/class and `lspci -nnvv` evidence | No electrical, signal integrity, waveform or analyzer testing |

QEMU's documented controller profile implements NVMe 1.4 with limitations. Exact OCP
references and installed-version behavior are described in [specifications](docs/specifications.md).
Unsupported optional logs skip only on explicit controller unsupported status; permission,
command syntax, malformed data, and transport errors fail.

## Reports and dashboard

Each `scripts/run.sh` invocation creates `reports/<UTC timestamp>-<pid>/` with:
`report.html`, `results.json`, `summary.json`, `summary.md`, and per-command evidence.
The JSON includes every pytest result, fixture errors, duration and failure details.
Raw binary stdout is preserved as Base64. `requirements/traceability.csv` maps requirement
IDs and test families; normalized reports add each parameterized test node ID, actual
status and failure details. Expected behavior lives in the CSV. Skips and uncollected
requirements show zero executed coverage.

```bash
python -m src.report_generator reports/YOUR-RUN/results.json
streamlit run src/dashboard.py
```

Open [the local dashboard](http://localhost:8501). It reads saved reports only, with
counts, pass rate, history, categories, coverage, health/controller details when present,
failure evidence and report downloads. An empty report directory shows an empty state.
Guest reports are collected into `reports/guest/`; the dashboard finds nested runs.
No execution values are fabricated. Unit fixture bytes are labeled in test sources.

### Browser workbench

Open [`ui/index.html`](ui/index.html) in a modern browser. The dashboard also runs from
any static file server, with no frontend installation or build step.

- **Import JSON** opens one or more `results.json` or `summary.json` files.
- **Open report folder** imports saved runs and their available controller, SMART,
  PCIe, reset, and command evidence. When both JSON reports are present, the dashboard
  uses the summary, which contains the run’s requirement matrix.
- **Test runs** lets you filter outcomes, inspect details, and download the active JSON.
- **Requirements** shows collected, executed, and passing cases for each requirement.

The initial reports are labeled demo data. Imported reports are read in the browser
and cleared on reload. Pass rate includes skips in the denominator. To run the
dashboard's report-model checks with Node.js 18 or later:

```sh
node --test ui/report.test.cjs
```

## CI and troubleshooting

GitHub Actions checks Python 3.11–3.13, lint/format, unit/mocked infrastructure tests,
and uploads reports. Emulator tests skip in ordinary CI. The separate **QEMU emulator
validation (manual)** workflow boots a real emulated controller on an Ubuntu hosted
runner; it does not test real NVMe hardware. Inspect its outcome before making CI claims.

- Missing `nvme`: run the Linux setup script inside Ubuntu, then `nvme version`.
- Permission denied: use the documented guest-only `sudo env PATH=...` command.
- Safety rejection: inspect config and sysfs; recreate `.vm/` after stopping the guest.
  Do not bypass the guard or substitute host disk paths.
- Slow boot: inspect `.vm/console.log`; TCG on Apple Silicon can take several minutes.
- SSH failure: run `python3 scripts/vm.py wait`; it obtains and pins the guest key.
- OCP skip: inspect `qemu-system-x86_64 -device nvme,help` and ensure `ocp=on`. The launcher enables it only when the installed QEMU exposes it.
- Unavailable Internet: install dependencies from a trusted local cache; guest setup
  cannot complete until Ubuntu packages and Python dependencies are available.
- Stale QMP socket: launcher checks whether the owned guest is alive before replacing it.
- Running suites together with reset: select `-m reset --isolated` in its own invocation.

See [test plan](docs/test-plan.md), [verification](docs/verification.md), and
[interview notes](docs/interview.md). Future work includes native ARM guests, strict
JSON schemas across more nvme-cli versions, seeded randomized transfer coverage,
QMP hard-fault scenarios, richer per-command requirement linkage, and lab-only physical
SSD support with an independently reviewed safety policy.
