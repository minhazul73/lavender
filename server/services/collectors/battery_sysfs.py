"""
Sysfs power_supply reading and aggregation helpers for battery telemetry.
"""

from __future__ import annotations

import os
from collections.abc import Callable

SYSFS_POWER_SUPPLY = "/sys/class/power_supply"

_NOT_CHARGING_STATE = "not charging"

_CHARGE_STATE_MAP = {
    "charging": "charging",
    "discharging": "discharging",
    "full": "full",
    "fully-charged": "full",
    _NOT_CHARGING_STATE: _NOT_CHARGING_STATE,
    "idle": _NOT_CHARGING_STATE,
}

ReadFileFn = Callable[[str], str | None]
ReadIntFn = Callable[[str, int], int]


def default_sysfs_result() -> dict:
    """Return initial empty battery dictionary structure."""
    return {
        "percentage": None,
        "state": "unknown",
        "temperature": None,
        "voltage": None,
        "energy_rate": None,
        "time_to_full": None,
        "time_to_empty": None,
        "energy": None,
        "energy_full": None,
        "capacity": None,
        "charging": False,
        "discharging": False,
        "online": False,
        "serial": None,
        "vendor": "",
        "model": "",
        "icon_name": "",
        "has_history": False,
        "battery_state": "unknown",
        "battery_level": "",
        "battery_capacity_str": "",
    }


def discover_sysfs_batteries() -> list[str]:
    """Find battery devices in /sys/class/power_supply."""
    if not os.path.isdir(SYSFS_POWER_SUPPLY):
        return []
    return [
        name for name in os.listdir(SYSFS_POWER_SUPPLY)
        if name.startswith(("bat", "qcom-battery")) or "battery" in name.lower()
    ]


def max_optional(current: float | None, candidate: float | None) -> float | None:
    """Return the larger of two optional float measurements."""
    if candidate is None:
        return current
    if current is None or candidate > current:
        return candidate
    return current


def _read_battery_temp(batt: str, read_int: ReadIntFn) -> float | None:
    """Read battery temperature in Celsius from sysfs."""
    tv = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/temp", 0)
    if tv <= 0:
        return None
    return tv / 1000.0 if tv > 1000 else tv / 10.0


def _read_battery_energy_rate(batt: str, voltage_uv: int, read_int: ReadIntFn) -> float | None:
    """Read battery power draw in Watts from power_now or current_now * voltage."""
    er = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/power_now", 0)
    if er > 0:
        return er / 1_000_000.0
    if voltage_uv > 0:
        cr = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/current_now", 0)
        if cr != 0:
            return abs(cr * voltage_uv) / 1_000_000_000_000.0
    return None


def _read_energy_wh(
    batt: str,
    energy_attr: str,
    charge_attr: str,
    voltage_uv: int,
    read_int: ReadIntFn,
) -> float | None:
    """Read an energy metric in Wh, falling back to charge * voltage when needed."""
    energy_uwh = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/{energy_attr}", 0)
    if energy_uwh > 0:
        return energy_uwh / 1_000_000.0
    if voltage_uv > 0:
        charge_uah = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/{charge_attr}", 0)
        if charge_uah > 0:
            return (charge_uah * voltage_uv) / 1_000_000_000_000.0
    return None


def _read_capacity_ratio(batt: str, read_int: ReadIntFn) -> tuple[bool, int, int]:
    """Read energy/charge full vs design values for battery health computation."""
    efd = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/energy_full_design", 0)
    ef = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/energy_full", 0)
    has_history = efd > 0
    if efd > 0 and ef > 0:
        return has_history, ef, efd

    cfd = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/charge_full_design", 0)
    cf = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/charge_full", 0)
    if cfd > 0 and cf > 0:
        return has_history, cf, cfd
    return has_history, 0, 0


def _extract_icon_name(batt: str, read_file: ReadFileFn) -> str | None:
    """Extract POWER_SUPPLY_ICON from battery uevent file if present."""
    iev = read_file(f"{SYSFS_POWER_SUPPLY}/{batt}/uevent")
    if not iev:
        return None
    for line in iev.splitlines():
        if line.startswith("POWER_SUPPLY_ICON="):
            return line.split("=", 1)[1].strip()
    return None


def read_battery_entry(batt: str, read_file: ReadFileFn, read_int: ReadIntFn) -> dict:
    """Collect all sysfs metrics for a single battery directory."""
    status = read_file(f"{SYSFS_POWER_SUPPLY}/{batt}/status")
    normalized_state = _CHARGE_STATE_MAP.get(status.lower()) if status else None
    voltage_uv = read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/voltage_now", 0)
    has_history, cap_num, cap_den = _read_capacity_ratio(batt, read_int)

    return {
        "cap": read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/capacity", 0),
        "state": normalized_state,
        "online": bool(read_int(f"{SYSFS_POWER_SUPPLY}/{batt}/online", 0)),
        "temp": _read_battery_temp(batt, read_int),
        "voltage": (voltage_uv / 1_000_000.0) if voltage_uv > 0 else None,
        "energy_rate": _read_battery_energy_rate(batt, voltage_uv, read_int),
        "serial": read_file(f"{SYSFS_POWER_SUPPLY}/{batt}/serial_number"),
        "vendor": read_file(f"{SYSFS_POWER_SUPPLY}/{batt}/manufacturer"),
        "model": read_file(f"{SYSFS_POWER_SUPPLY}/{batt}/model_name"),
        "icon_name": _extract_icon_name(batt, read_file),
        "has_history": has_history,
        "cap_num": cap_num,
        "cap_den": cap_den,
        "energy_full": _read_energy_wh(batt, "energy_full", "charge_full", voltage_uv, read_int),
        "energy": _read_energy_wh(batt, "energy_now", "charge_now", voltage_uv, read_int),
    }


def finalize_sysfs_result(
    result: dict,
    total_pct: int,
    pct_count: int,
    cap_num: int,
    cap_den: int,
) -> dict:
    """Compute aggregate percentage, health capacity, and derived display fields."""
    if pct_count > 0:
        result["percentage"] = total_pct // pct_count
    if cap_den > 0:
        result["capacity"] = round((cap_num / cap_den) * 100, 1)

    if result["percentage"] is not None:
        result["battery_level"] = f"{result['percentage']}%"
    result["battery_state"] = result["state"]

    if result["capacity"] is not None:
        result["battery_capacity_str"] = f"{result['capacity']}%"
    elif result["has_history"]:
        result["battery_capacity_str"] = "unknown"
    else:
        result["battery_capacity_str"] = "N/A"

    result["charging"] = result["state"] in ("charging", "full")
    result["discharging"] = result["state"] == "discharging"
    return result


def collect_sysfs_batteries(
    batteries: list[str],
    read_file: ReadFileFn,
    read_int: ReadIntFn,
) -> dict:
    """Aggregate sysfs telemetry across discovered battery entries."""
    result = default_sysfs_result()
    if not batteries:
        return result

    total_pct = 0
    pct_count = 0
    cap_num = 0
    cap_den = 0

    for batt in batteries:
        entry = read_battery_entry(batt, read_file, read_int)
        if entry["cap"] >= 0:
            total_pct += entry["cap"]
            pct_count += 1
        if entry["state"]:
            result["state"] = entry["state"]
        if entry["online"]:
            result["online"] = True
        result["temperature"] = max_optional(result["temperature"], entry["temp"])
        result["voltage"] = max_optional(result["voltage"], entry["voltage"])
        result["energy_rate"] = max_optional(result["energy_rate"], entry["energy_rate"])
        for field in ("serial", "vendor", "model", "icon_name", "energy_full", "energy"):
            if entry[field]:
                result[field] = entry[field]
        if entry["has_history"]:
            result["has_history"] = True
        cap_num += entry["cap_num"]
        cap_den += entry["cap_den"]

    return finalize_sysfs_result(result, total_pct, pct_count, cap_num, cap_den)
