import json

import pytest

from src.log_parser import ocp_extended, smart


@pytest.fixture
def health():
    return dict(
        critical_warning=0,
        temperature=300,
        available_spare=0,
        percentage_used=0,
        data_units_read=0,
        data_units_written=0,
        host_read_commands=0,
        host_write_commands=0,
    )


@pytest.fixture
def limits():
    return dict(
        critical_warning=0,
        available_spare_min=0,
        percentage_used_max=100,
        temperature_kelvin_max=373,
    )


def test_health_schema(health, limits):
    assert smart(json.dumps(health).encode(), limits) == health


@pytest.mark.parametrize(
    "field,value",
    [
        ("temperature", 0),
        ("temperature", 374),
        ("critical_warning", 1),
        ("available_spare", 101),
        ("percentage_used", 101),
        ("host_read_commands", True),
        ("host_write_commands", "0"),
    ],
)
def test_health_invalid(health, limits, field, value):
    health[field] = value
    with pytest.raises(ValueError):
        smart(json.dumps(health).encode(), limits)


def test_missing_health_field(health, limits):
    del health["temperature"]
    with pytest.raises(KeyError):
        smart(json.dumps(health).encode(), limits)


def test_ocp_binary_fixture():
    # Explicit synthetic unit fixture; never presented as device execution.
    raw = bytearray(512)
    raw[:16] = (4096).to_bytes(16, "little")
    raw[494:496] = (5).to_bytes(2, "little")
    raw[496:] = bytes.fromhex("c5af1028eabff2a49c4f6f7cc914d5af")
    assert ocp_extended(raw)["physical_media_units_written"] == 4096
    raw[494] = 4
    with pytest.raises(ValueError):
        ocp_extended(raw)
    with pytest.raises(ValueError):
        ocp_extended(b"")


def test_nvme_cli_28_aliases(health, limits):
    health["avail_spare"] = health.pop("available_spare")
    health["percent_used"] = health.pop("percentage_used")
    parsed = smart(json.dumps(health).encode(), limits)
    assert parsed["available_spare"] == 0
    assert parsed["percentage_used"] == 0
