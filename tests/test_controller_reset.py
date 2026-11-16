import json
from pathlib import Path

import pytest

from src.log_parser import smart

pytestmark = [pytest.mark.reset, pytest.mark.requirement("RST-001")]


def test_controller_reset(device, isolated, wait_ready, request):
    device.approve()
    device.nvme("reset")
    elapsed = wait_ready(device)
    registers = device.nvme("show-regs", "-o", "json").json()
    assert int(registers["csts"]) & 1
    smart(device.nvme("smart-log", "-o", "json").stdout, device.config["thresholds"])
    (Path(request.config.getoption("--evidence")) / "recovery.json").write_text(
        json.dumps({"elapsed_seconds": elapsed, "scenario": "controller-reset"})
    )
