#!/usr/bin/env bash
set -euo pipefail
[[ $(uname -s) == Linux ]] || { echo 'Run this inside Ubuntu 24.04'; exit 1; }
sudo apt-get update
sudo apt-get install -y python3-venv nvme-cli pciutils qemu-system-x86 qemu-utils cloud-image-utils
python3 -m venv .venv
.venv/bin/pip install -e '.[dev,dashboard]'
nvme version
qemu-system-x86_64 --version
