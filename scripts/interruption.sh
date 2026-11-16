#!/usr/bin/env bash
# Host only. QMP quit terminates the owned emulator without guest shutdown.
set -euo pipefail
cd "$(dirname "$0")/.."
ssh_guest=(ssh -i .vm/key -p 2222 -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=.vm/known_hosts ubuntu@127.0.0.1)
"${ssh_guest[@]}" 'cd framework && sudo env NVME_RECOVERY_PHASE=prepare PATH="$PWD/.venv/bin:$PATH" bash scripts/run.sh -m recovery --emulator'
python3 scripts/vm.py collect --label before-interruption
python3 scripts/vm.py stop
# QMP quit is emulator termination, not guest poweroff; wait for image lock release.
sleep 2
python3 scripts/vm.py start
python3 scripts/vm.py wait
status=0
"${ssh_guest[@]}" 'cd framework && sudo env NVME_RECOVERY_PHASE=verify PATH="$PWD/.venv/bin:$PATH" bash scripts/run.sh -m recovery --emulator' || status=$?
python3 scripts/vm.py collect --label after-interruption
exit "$status"
