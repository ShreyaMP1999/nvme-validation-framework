"""Mock Linux sysfs and command responses; no device access in these tests."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import yaml

from src.device_manager import Device, SafetyError
from src.nvme_runner import Result


@pytest.fixture
def rig(tmp_path):
    config = yaml.safe_load(Path("config/default.yaml").read_text())
    runner = Mock()
    ctrl = {"sn": config["serial"], "mn": config["model"], "vid": 6966, "ssvid": 6966, "cntlid": 0}
    ns = {"nsze": 131072, "flbas": 0, "lbafs": [{"ds": 9, "ms": 0}]}
    tree = {"blockdevices": [{"name": "nvme0n1", "type": "disk", "mountpoints": [None]}]}

    def command(argv, **kwargs):
        obj = tree if argv[0] == "lsblk" else ctrl if argv[1] == "id-ctrl" else ns
        return Result(argv, 0, json.dumps(obj).encode(), b"", 0)

    runner.run.side_effect = command
    block = tmp_path / "class/block/nvme0n1"
    pci = tmp_path / "devices/0000:00:04.0"
    pci.mkdir(parents=True)
    block.mkdir(parents=True)
    (block / "device").symlink_to(pci, target_is_directory=True)
    (block / "holders").mkdir()
    (block / "size").write_text("131072")
    (pci / "vendor").write_text("0x1b36")
    (pci / "device").write_text("0x0010")
    controller = tmp_path / "class/nvme/nvme0"
    controller.mkdir(parents=True)
    (controller / "device").symlink_to(pci, target_is_directory=True)
    (controller / "serial").write_text(config["serial"])
    return Device(config, runner, tmp_path), ctrl, tree, block, pci


@pytest.fixture
def fake_block():
    original = Path.stat
    read_original = Path.read_text

    def read_text(path, *args, **kwargs):
        if str(path) == "/proc/swaps":
            return "Filename Type Size Used Priority\n"
        return read_original(path, *args, **kwargs)

    def stat(path, *args, **kwargs):
        if str(path) == "/dev/nvme0n1":
            return SimpleNamespace(st_mode=0o060660)
        return original(path, *args, **kwargs)

    with patch.object(Path, "stat", stat), patch.object(Path, "read_text", read_text):
        yield


def test_approved_qemu(rig, fake_block):
    device, _, _, _, pci = rig
    assert device.approve() == pci
    assert device.lba_size == 512


@pytest.mark.parametrize("field,value", [("sn", "HOSTDISK"), ("mn", "Real SSD")])
def test_identity_denied(rig, fake_block, field, value):
    d, ctrl, _, _, _ = rig
    ctrl[field] = value
    with pytest.raises(SafetyError):
        d.approve()


@pytest.mark.parametrize("field,value", [("vendor", "0x8086"), ("device", "0xffff")])
def test_pci_denied(rig, fake_block, field, value):
    d, _, _, _, pci = rig
    (pci / field).write_text(value)
    with pytest.raises(SafetyError):
        d.approve()


def test_mounted_child_denied(rig, fake_block):
    d, _, tree, _, _ = rig
    tree["blockdevices"][0]["children"] = [{"type": "part", "mountpoints": ["/"]}]
    with pytest.raises(SafetyError):
        d.approve()


def test_holder_denied(rig, fake_block):
    d, _, _, block, _ = rig
    (block / "holders/dm-0").touch()
    with pytest.raises(SafetyError):
        d.approve()


def test_wrong_capacity_denied(rig, fake_block):
    d, _, _, block, _ = rig
    (block / "size").write_text("999")
    with pytest.raises(SafetyError):
        d.approve()


def test_unknown_path_denied(rig):
    d, *_ = rig
    d.namespace = "/dev/sda"
    with pytest.raises(SafetyError):
        d.approve()
