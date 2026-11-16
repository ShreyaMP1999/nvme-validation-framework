import json
from pathlib import Path

import pytest

from src.log_parser import smart

pytestmark = [pytest.mark.logs, pytest.mark.requirement("LOG-001")]


def optional(device, command, *args):
    r = device.nvme(command, *args, check=False)
    if r.returncode and r.nvme_status in (0x01, 0x109):
        pytest.skip("Controller explicitly reports this log unsupported")
    assert r.returncode == 0, r.stderr.decode(errors="replace")
    return r


def test_health(device, request):
    result = optional(device, "smart-log", "-o", "json")
    parsed = smart(result.stdout, device.config["thresholds"])
    (Path(request.config.getoption("--evidence")) / "smart.json").write_text(
        json.dumps(parsed, indent=2)
    )


def test_error_log(device):
    value = optional(device, "error-log", "--log-entries=1", "-o", "json").json()
    entries = value if isinstance(value, list) else value["errors"]
    assert len(entries) == 1
    assert isinstance(entries[0]["error_count"], int)


def test_firmware_log(device):
    value = optional(device, "fw-log", "-o", "json").json()
    # nvme-cli versions may wrap slot fields under the controller name.
    if "afi" not in value:
        value = next(iter(value.values()))
    afi = value.get("afi", value.get("Active Firmware Slot (afi)"))
    assert isinstance(afi, int) and afi & 7 == 1
