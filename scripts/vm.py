"""Disposable x86 Ubuntu guest; TCG works on Intel and Apple Silicon hosts.

Uses cloud-init seed media, a virtio OS disk, and a separate 64 MiB NVMe disk.
Never accepts a host block device as a backing store.
"""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VM = ROOT / ".vm"


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)


def ssh(*args, check=True, **kwargs):
    return subprocess.run(
        [
            "ssh",
            "-i",
            str(VM / "key"),
            "-p",
            "2222",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=5",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            f"UserKnownHostsFile={VM / 'known_hosts'}",
            "ubuntu@127.0.0.1",
            *args,
        ],
        check=check,
        **kwargs,
    )


def prepare():
    VM.mkdir(exist_ok=True)
    if not (VM / "key").exists():
        run("ssh-keygen", "-t", "ed25519", "-N", "", "-f", VM / "key")
    key = (VM / "key.pub").read_text().strip()
    seed = VM / "seed"
    seed.mkdir(exist_ok=True)
    (seed / "meta-data").write_text("instance-id: nvme-validation-v1\nlocal-hostname: nvme-lab\n")
    (seed / "user-data").write_text(
        "#cloud-config\nusers:\n  - default\nssh_authorized_keys:\n  - "
        + key
        + "\npackage_update: true\npackages: [nvme-cli, pciutils, python3-venv]\n"
    )
    if not (VM / "seed.iso").exists():
        if shutil.which("cloud-localds"):
            run("cloud-localds", VM / "seed.iso", seed / "user-data", seed / "meta-data")
        elif platform.system() == "Darwin":
            run(
                "hdiutil",
                "makehybrid",
                "-iso",
                "-joliet",
                "-default-volume-name",
                "cidata",
                "-o",
                VM / "seed.iso",
                seed,
            )
        else:
            raise RuntimeError("Install cloud-image-utils (cloud-localds)")
    base = VM / "ubuntu.qcow2"
    if not base.exists():
        url = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
        print(f"Downloading {url}", flush=True)
        partial = VM / "download.partial"
        urllib.request.urlretrieve(url, partial)
        partial.rename(base)
    if not (VM / "os.qcow2").exists():
        run("qemu-img", "create", "-f", "qcow2", "-F", "qcow2", "-b", base, VM / "os.qcow2", "8G")
    if not (VM / "namespace.raw").exists():
        with (VM / "namespace.raw").open("xb") as f:
            f.truncate(64 * 1024 * 1024)
    if (VM / "namespace.raw").is_symlink() or not (VM / "namespace.raw").is_file():
        raise RuntimeError("Backing image must be a regular local file")


def qmp(command):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(10)
        original = Path.cwd()
        try:
            os.chdir(VM)
            sock.connect("qmp.sock")
        finally:
            os.chdir(original)
        file = sock.makefile("rwb")
        json.loads(file.readline())
        for cmd in ["qmp_capabilities", command]:
            file.write((json.dumps({"execute": cmd}) + "\n").encode())
            file.flush()
            while True:
                reply = json.loads(file.readline())
                if "error" in reply:
                    raise RuntimeError(reply["error"])
                if "return" in reply:
                    break


def start():
    prepare()
    if (VM / "qmp.sock").exists():
        try:
            qmp("query-status")
        except (OSError, ValueError):
            (VM / "qmp.sock").unlink(missing_ok=True)
        else:
            raise RuntimeError("Guest already running")
    help_text = run(
        "qemu-system-x86_64", "-device", "nvme,help", capture_output=True
    ).stdout.decode()
    ocp = ",ocp=on" if "ocp=" in help_text else ""
    (VM / "qemu-version.txt").write_text(
        run("qemu-system-x86_64", "--version", capture_output=True).stdout.decode() + help_text
    )
    argv = [
        "qemu-system-x86_64",
        "-machine",
        "q35,accel=tcg",
        "-m",
        "1536",
        "-smp",
        "2",
        "-display",
        "none",
        "-daemonize",
        "-pidfile",
        str(VM / "qemu.pid"),
        "-serial",
        f"file:{VM / 'console.log'}",
        "-qmp",
        "unix:qmp.sock,server=on,wait=off",
        "-drive",
        f"file={VM / 'os.qcow2'},if=virtio,format=qcow2",
        "-drive",
        f"file={VM / 'seed.iso'},media=cdrom,readonly=on",
        "-drive",
        f"file={VM / 'namespace.raw'},if=none,id=nvm,format=raw,cache=none",
        "-device",
        "nvme,serial=NVMEVALIDATION01,drive=nvm" + ocp,
        "-netdev",
        "user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22",
        "-device",
        "virtio-net-pci,netdev=net0",
    ]
    run(*argv, cwd=VM)
    print(f"Guest starting on {platform.machine()} via portable TCG; see .vm/console.log")


def wait():
    # Pin the host key through the local QEMU serial channel, not unauthenticated SSH.
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        text = (VM / "console.log").read_text(errors="replace")
        import re

        match = re.search(r"(ssh-ed25519 [A-Za-z0-9+/=]+)", text)
        if match:
            (VM / "known_hosts").write_text("[127.0.0.1]:2222 " + match[1] + "\n")
        if (VM / "known_hosts").exists():
            result = ssh(
                "cloud-init status --wait >/dev/null",
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=300,
            )
            if result.returncode == 0:
                return
        time.sleep(5)
    raise TimeoutError("Guest boot/setup timeout; inspect .vm/console.log")


def deploy():
    archive = VM / "source.tar.gz"
    import tarfile

    with tarfile.open(archive, "w:gz") as tar:
        for path in ROOT.iterdir():
            if path.name not in [".vm", ".git", ".venv", ".pytest_cache", ".ruff_cache", "reports"]:
                tar.add(path, arcname=path.name)
    with archive.open("rb") as stream:
        ssh("mkdir -p ~/framework; tar xzf - -C ~/framework", stdin=stream)
    ssh("cd ~/framework && python3 -m venv .venv && .venv/bin/pip install -e .")


def collect(label):
    out = ROOT / "reports" / label
    out.mkdir(parents=True, exist_ok=True)
    archive = VM / "reports.tar.gz"
    with archive.open("wb") as stream:
        ssh("cd ~/framework && tar czf - reports", stdout=stream)
    import tarfile

    with tarfile.open(archive) as tar:
        tar.extractall(out, filter="data")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "wait", "deploy", "stop", "collect"])
    parser.add_argument("--label", default="guest")
    args = parser.parse_args()
    if args.action == "start":
        start()
    elif args.action == "wait":
        wait()
    elif args.action == "deploy":
        deploy()
    elif args.action == "stop":
        qmp("quit")
    elif args.action == "collect":
        collect(args.label)
