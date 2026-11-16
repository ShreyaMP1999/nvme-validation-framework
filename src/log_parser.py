"""Strict schemas for the subset of health information this profile validates."""

import json


def smart(raw: bytes, limits: dict) -> dict:
    data = json.loads(raw)
    for canonical, alias in [
        ("available_spare", "avail_spare"),
        ("percentage_used", "percent_used"),
    ]:
        if canonical not in data and alias in data:
            data[canonical] = data[alias]
    keys = [
        "critical_warning",
        "temperature",
        "available_spare",
        "percentage_used",
        "data_units_read",
        "data_units_written",
        "host_read_commands",
        "host_write_commands",
    ]
    for key in keys:
        value = data[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{key} must be a nonnegative integer")
    if data["critical_warning"] != limits["critical_warning"]:
        raise ValueError("Critical warning threshold exceeded")
    if not limits["available_spare_min"] <= data["available_spare"] <= 100:
        raise ValueError("Available spare outside limits")
    if data["percentage_used"] > limits["percentage_used_max"]:
        raise ValueError("Wear threshold exceeded")
    if not 0 < data["temperature"] <= limits["temperature_kelvin_max"]:
        raise ValueError("Temperature outside Kelvin limits")
    return data


def ocp_extended(raw: bytes) -> dict:
    if len(raw) != 512:
        raise ValueError("OCP C0 log must be exactly 512 bytes")
    version = int.from_bytes(raw[494:496], "little")
    guid = raw[496:512].hex()
    if version != 5 or guid != "c5af1028eabff2a49c4f6f7cc914d5af":
        raise ValueError("Not the QEMU OCP extended SMART version 5 profile")
    return {
        "version": version,
        "guid": guid,
        "physical_media_units_written": int.from_bytes(raw[:16], "little"),
        "physical_media_units_read": int.from_bytes(raw[16:32], "little"),
    }
