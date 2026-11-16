"""Run inside a guest in two invocations around host-controlled QEMU termination."""

import os
from pathlib import Path

import pytest

from src.validators import pattern, transfer_args

pytestmark = [pytest.mark.recovery, pytest.mark.requirement("REC-001")]


def test_interruption_checkpoint(device, tmp_path):
    phase = os.environ.get("NVME_RECOVERY_PHASE")
    if phase not in ("prepare", "verify"):
        pytest.skip("Use scripts/interruption.sh on the QEMU host")
    device.approve()
    args = transfer_args(64, 8, device.lba_size, int(device.ns["nsze"]))
    expected = pattern(device.lba_size * 8, "interruption-checkpoint")
    data: Path = tmp_path / "checkpoint.bin"
    if phase == "prepare":
        data.write_bytes(expected)
        device.nvme("write", *args, f"--data={data}", namespace=True)
        device.nvme("flush", namespace=True)
    else:
        device.nvme("read", *args, f"--data={data}", namespace=True)
        assert data.read_bytes() == expected
        device.nvme("smart-log", "-o", "json")
