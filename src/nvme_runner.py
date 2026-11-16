"""Bounded subprocess execution with raw, per-command failure evidence."""

import base64
import json
import re
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Result:
    argv: list[str]
    returncode: int
    stdout: bytes
    stderr: bytes
    elapsed: float

    def json(self):
        return json.loads(self.stdout)

    @property
    def nvme_status(self) -> int | None:
        """Decode CLI status text, removing DNR/MORE flags but retaining SCT and SC."""
        text = (self.stdout + self.stderr).decode(errors="replace")
        match = re.search(r"\((0x[0-9a-fA-F]+)\)", text)
        return int(match[1], 16) & 0x7FF if match else None


class CommandError(RuntimeError):
    def __init__(self, result: Result):
        self.result = result
        super().__init__(
            f"{result.argv}: rc={result.returncode}: {result.stderr.decode(errors='replace')}"
        )


class Runner:
    def __init__(self, evidence: Path, timeout: float = 20):
        self.evidence = evidence
        self.timeout = timeout

    def run(self, argv: list[str], *, check: bool = True) -> Result:
        start = time.monotonic()
        try:
            p = subprocess.run(argv, capture_output=True, timeout=self.timeout, check=False)
            result = Result(argv, p.returncode, p.stdout, p.stderr, time.monotonic() - start)
        except subprocess.TimeoutExpired as exc:
            result = Result(
                argv, 124, exc.stdout or b"", exc.stderr or b"timed out", time.monotonic() - start
            )
        except OSError as exc:
            result = Result(argv, 127, b"", str(exc).encode(), time.monotonic() - start)
        self.evidence.mkdir(parents=True, exist_ok=True)
        record = dict(
            argv=argv,
            returncode=result.returncode,
            elapsed=result.elapsed,
            stdout_base64=base64.b64encode(result.stdout).decode(),
            stdout=result.stdout.decode(errors="replace"),
            stderr=result.stderr.decode(errors="replace"),
        )
        (self.evidence / f"{time.time_ns()}-{uuid.uuid4().hex[:8]}.json").write_text(
            json.dumps(record, indent=2)
        )
        if check and result.returncode:
            raise CommandError(result)
        return result
