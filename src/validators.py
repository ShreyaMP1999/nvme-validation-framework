"""Transfer range and deterministic data checks independent of infrastructure."""

import hashlib


def transfer_args(slba: int, blocks: int, lba_size: int, nsze: int) -> list[str]:
    if slba < 0 or blocks < 1 or slba + blocks > nsze or lba_size not in (512, 4096):
        raise ValueError("Unaligned/unsupported transfer or LBA range outside namespace")
    return [
        f"--start-block={slba}",
        f"--block-count={blocks - 1}",
        f"--data-size={blocks * lba_size}",
    ]


def pattern(size: int, seed: str = "nvme-validation") -> bytes:
    if size < 0:
        raise ValueError("Pattern size cannot be negative")
    return hashlib.shake_256(seed.encode()).digest(size)
