import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from src.nvme_runner import CommandError, Runner


def test_real_subprocess_and_evidence(tmp_path):
    result = Runner(tmp_path).run([sys.executable, "-c", 'print("hello")'])
    assert result.stdout == b"hello\n"
    evidence = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert evidence["returncode"] == 0
    assert evidence["argv"][0] == sys.executable


@pytest.mark.parametrize("check", [True, False])
def test_command_failure(tmp_path, check):
    runner = Runner(tmp_path)
    with patch(
        "subprocess.run", return_value=subprocess.CompletedProcess(["nvme"], 2, b"", b"bad")
    ):
        if check:
            with pytest.raises(CommandError, match="bad"):
                runner.run(["nvme"], check=check)
        else:
            assert runner.run(["nvme"], check=check).returncode == 2
    assert len(list(tmp_path.glob("*.json"))) == 1


def test_timeout(tmp_path):
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(["x"], 1, b"partial")):
        with pytest.raises(CommandError) as exc:
            Runner(tmp_path).run(["x"])
    assert exc.value.result.returncode == 124
    assert exc.value.result.stdout == b"partial"


def test_missing_tool(tmp_path):
    with pytest.raises(CommandError) as exc:
        Runner(tmp_path).run([str(Path("/nonexistent/nvme-tool"))])
    assert exc.value.result.returncode == 127


@pytest.mark.parametrize(
    "raw,expected",
    [
        (b"NVMe status: Compare Failure (0x4285)", 0x285),
        (b"NVMe status: LBA Out of Range (0x4080)", 0x80),
        (b"NVMe status: Invalid Namespace (0x400b)", 0x0B),
        (b"Permission denied", None),
    ],
)
def test_nvme_status_preserves_status_type(raw, expected):
    from src.nvme_runner import Result

    assert Result(["nvme"], 1, b"", raw, 0).nvme_status == expected
