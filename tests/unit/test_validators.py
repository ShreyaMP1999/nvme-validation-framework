import pytest

from src.validators import pattern, transfer_args


@pytest.mark.parametrize(
    "slba,blocks,size,nsze",
    [(-1, 1, 512, 8), (0, 0, 512, 8), (8, 1, 512, 8), (0, 1, 520, 8), (7, 2, 512, 8)],
)
def test_bad_ranges(slba, blocks, size, nsze):
    with pytest.raises(ValueError):
        transfer_args(slba, blocks, size, nsze)


@pytest.mark.parametrize("size", [512, 4096])
def test_last_lba(size):
    assert transfer_args(7, 1, size, 8) == [
        "--start-block=7",
        "--block-count=0",
        f"--data-size={size}",
    ]


def test_pattern_deterministic():
    assert pattern(4096) == pattern(4096)
    assert pattern(4096, "other") != pattern(4096)
    assert len(pattern(511)) == 511
    with pytest.raises(ValueError):
        pattern(-1)
