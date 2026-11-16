"""Explicit opt-in hardware access; ordinary pytest runs never touch devices."""

import platform
import time
from pathlib import Path

import pytest
import yaml

from src.device_manager import Device
from src.nvme_runner import Runner


@pytest.fixture(scope="session")
def config(request):
    return yaml.safe_load(Path(request.config.getoption("--config")).read_text())


@pytest.fixture
def device(request, config):
    if not request.config.getoption("--emulator"):
        pytest.skip("Requires --emulator and a dedicated Linux QEMU guest")
    if platform.system() != "Linux":
        pytest.fail("NVMe tests must run inside the Linux guest")
    root = Path(request.config.getoption("--evidence"))
    runner = Runner(root / "evidence" / request.node.name, config["command_timeout"])
    d = Device(config, runner)
    d.approve()
    root.mkdir(parents=True, exist_ok=True)
    import json

    (root / "controller.json").write_text(json.dumps(d.identity, indent=2))
    return d


@pytest.fixture
def isolated(request):
    if not request.config.getoption("--isolated"):
        pytest.skip("Reset requires --isolated and a separate invocation")
    selected = request.session.items
    if any(not item.get_closest_marker("reset") for item in selected):
        pytest.fail("Select only reset tests with -m reset")


@pytest.fixture
def wait_ready():
    def wait(device):
        start = time.monotonic()
        last = None
        while time.monotonic() - start < device.config["recovery_timeout"]:
            try:
                device.approve()
                return time.monotonic() - start
            except (RuntimeError, OSError, ValueError) as exc:
                last = exc
                time.sleep(0.5)
        raise TimeoutError(f"Controller did not recover: {last}")

    return wait
