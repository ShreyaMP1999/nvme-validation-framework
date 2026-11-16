from pathlib import Path

import pytest

from src.validators import pattern, transfer_args

pytestmark = [pytest.mark.io, pytest.mark.requirement("IO-001")]


def exercise(device, tmp_path: Path, slba: int, blocks: int):
    device.approve()
    args = transfer_args(slba, blocks, device.lba_size, int(device.ns["nsze"]))
    data = pattern(blocks * device.lba_size, str(slba))
    source, target = tmp_path / "pattern.bin", tmp_path / "readback.bin"
    source.write_bytes(data)
    device.nvme("write", *args, f"--data={source}", namespace=True)
    device.nvme("flush", namespace=True)
    device.nvme("read", *args, f"--data={target}", namespace=True)
    assert target.read_bytes() == data
    return args, source


@pytest.mark.parametrize("position,blocks", [("first", 1), ("middle", 8), ("last", 1)])
def test_write_read_flush(device, tmp_path, position, blocks):
    slba = {"first": 0, "middle": 128, "last": int(device.ns["nsze"]) - 1}[position]
    exercise(device, tmp_path, slba, blocks)


def test_compare_match_and_mismatch(device, tmp_path):
    if not int(device.identity["oncs"]) & 1:
        pytest.skip("Identify ONCS does not advertise Compare")
    args, source = exercise(device, tmp_path, 32, 1)
    device.nvme("compare", *args, f"--data={source}", namespace=True)
    source.write_bytes(bytes(b ^ 255 for b in source.read_bytes()))
    result = device.nvme("compare", *args, f"--data={source}", namespace=True, check=False)
    assert result.returncode != 0
    assert result.nvme_status == 0x285


def test_out_of_range_read_rejected(device, tmp_path):
    result = device.nvme(
        "read",
        f"--start-block={device.ns['nsze']}",
        "--block-count=0",
        f"--data-size={device.lba_size}",
        f"--data={tmp_path / 'outside'}",
        namespace=True,
        check=False,
    )
    assert result.returncode != 0
    assert result.nvme_status == 0x80
