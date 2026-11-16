"""Fail-closed guard for one explicitly approved disposable guest namespace."""

import re
import stat
from pathlib import Path

from src.nvme_runner import Runner


class SafetyError(RuntimeError):
    """The target has not met the disposable device policy."""


class Device:
    def __init__(self, config: dict, runner: Runner, sysroot: Path = Path("/sys")):
        self.config, self.runner, self.sysroot = config, runner, sysroot
        self.controller = config["controller"]
        self.namespace = config["namespace"]
        self.identity = {}
        self.ns = {}

    def nvme(self, command: str, *args: str, namespace: bool = False, check: bool = True):
        return self.runner.run(
            ["nvme", command, self.namespace if namespace else self.controller, *args], check=check
        )

    def identify(self):
        self.identity = self.nvme("id-ctrl", "-o", "json").json()
        self.ns = self.nvme("id-ns", "-o", "json", namespace=True).json()
        return self.identity, self.ns

    def approve(self):
        c = self.config
        if not re.fullmatch(r"/dev/nvme[0-9]+n1", self.namespace):
            raise SafetyError("Only namespace 1 of a direct NVMe device is allowed")
        if self.controller != self.namespace.rsplit("n", 1)[0]:
            raise SafetyError("Controller/namespace mismatch")
        if Path(self.namespace).is_symlink() or not stat.S_ISBLK(
            Path(self.namespace).stat().st_mode
        ):
            raise SafetyError("Target must be a direct block device")
        self.identify()
        if self.identity.get("sn", "").strip() != c["serial"]:
            raise SafetyError("Serial does not match the dedicated emulator")
        if self.identity.get("mn", "").strip() != c["model"]:
            raise SafetyError("Controller model is not approved QEMU model")
        block = self.sysroot / "class/block" / Path(self.namespace).name
        # Modern kernels expose a virtual subsystem namespace under native multipath.
        # Bind namespace identity to the selected controller before inspecting its PCI parent.
        bound = self.nvme("id-ctrl", "-o", "json", namespace=True).json()
        for field in ["sn", "mn", "vid", "ssvid", "cntlid"]:
            if field not in self.identity or bound.get(field) != self.identity[field]:
                raise SafetyError("Namespace does not belong to the approved controller")
        controller_sys = self.sysroot / "class/nvme" / Path(self.controller).name
        if (controller_sys / "serial").read_text().strip() != c["serial"]:
            raise SafetyError("Sysfs controller serial mismatch")
        pci = (controller_sys / "device").resolve()
        if not (pci / "vendor").exists():
            raise SafetyError("PCI device missing")
        for field, expected in [("vendor", c["vendor"]), ("device", c["device_id"])]:
            if (pci / field).read_text().strip() != expected:
                raise SafetyError(f"Unapproved PCI {field}")
        size = int((block / "size").read_text()) * 512
        if size != c["namespace_bytes"]:
            raise SafetyError("Namespace must be exactly the configured disposable image size")
        tree = self.runner.run(
            ["lsblk", "--json", "--output", "NAME,MOUNTPOINTS,TYPE", self.namespace]
        ).json()

        def unused(nodes):
            return all(
                not any(n.get("mountpoints") or [])
                and n.get("type") in ("disk", "part")
                and unused(n.get("children", []))
                for n in nodes
            )

        if not unused(tree["blockdevices"]):
            raise SafetyError("Namespace or descendant is mounted or used by a mapper")
        for node in [block, *block.glob(f"{block.name}p*")]:
            if any((node / "holders").iterdir()):
                raise SafetyError("Namespace has active block holders")
        swaps = Path("/proc/swaps").read_text().splitlines()[1:]
        if any(line.split()[0].startswith(self.namespace) for line in swaps):
            raise SafetyError("Namespace contains active swap")
        return pci

    @property
    def lba_size(self) -> int:
        fmt = self.ns["lbafs"][int(self.ns["flbas"]) & 15]
        if int(fmt.get("ms", 0)):
            raise SafetyError("Metadata namespace is outside this test profile")
        return 1 << int(fmt["ds"])
