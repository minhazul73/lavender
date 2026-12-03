"""
Battery info collector from sysfs power_supply and upower.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
from dataclasses import dataclass

from server.core.config import SSE_BATTERY_INTERVAL_MS
from server.services.live_buffer import MetricCollector
from server.utils.async_safety import assert_not_in_running_loop

_SYSFS_POWER_SUPPLY = "/sys/class/power_supply"

_CHARGE_STATE_MAP = {
    "charging": "charging",
    "discharging": "discharging",
    "full": "full",
    "fully-charged": "full",
    "not charging": "not charging",
    "idle": "not charging",
}

_UPOWER_FLOAT_UNITS: dict[str, tuple[str, ...]] = {
    "temperature": ("degrees C", "°C"),
    "voltage": ("V",),
    "energy rate": ("W",),
    "energy_rate": ("W",),
    "energy": ("Wh",),
    "energy full": ("Wh",),
    "energy_full": ("Wh",),
}

_UPOWER_STR_FIELDS: dict[str, str] = {
    "state": "state",
    "time to full": "time_to_full",
    "time_to_full": "time_to_full",
    "time to empty": "time_to_empty",
    "time_to_empty": "time_to_empty",
    "serial": "serial",
    "vendor": "vendor",
    "model": "model",
    "icon name": "icon_name",
    "icon_name": "icon_name",
}


def _read_file(path: str) -> str | None:
    import server.services.live as live
    return live._read_file(path)


def _read_int(path: str, default: int = 0) -> int:
    import server.services.live as live
    return live._read_int(path, default)


@dataclass
class BatteryInfo:
    percentage: int | None = None
    state: str = "unknown"
    temperature: float | None = None
    voltage: float | None = None
    energy_rate: float | None = None
    time_to_full: int | None = None  # seconds
    time_to_empty: int | None = None
    energy: float | None = None  # Wh
    energy_full: float | None = None
    capacity: int | None = None  # design capacity Wh
    discharging: bool = False
    charging: bool = False
    online: bool = False
    serial: str | None = None
    vendor: str = ""
    model: str = ""
    icon_name: str = ""
    has_history: bool = False
    # Derived
    battery_state: str = "unknown"
    battery_level: str = ""
    battery_capacity_str: str = ""


def _default_sysfs_result() -> dict:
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


def _max_optional(current: float | None, candidate: float | None) -> float | None:
    """Return the larger of two optional float measurements."""
    if candidate is None:
        return current
    if current is None or candidate > current:
        return candidate
    return current


def _read_battery_temp(batt: str) -> float | None:
    """Read battery temperature in Celsius from sysfs."""
    tv = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/temp", 0)
    if tv <= 0:
        return None
    return tv / 1000.0 if tv > 1000 else tv / 10.0


def _read_battery_energy_rate(batt: str, voltage_uv: int) -> float | None:
    """Read battery power draw in Watts from power_now or current_now * voltage."""
    er = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/power_now", 0)
    if er > 0:
        return er / 1_000_000.0
    if voltage_uv > 0:
        cr = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/current_now", 0)
        if cr != 0:
            return abs(cr * voltage_uv) / 1_000_000_000_000.0
    return None


def _read_energy_wh(
    batt: str,
    energy_attr: str,
    charge_attr: str,
    voltage_uv: int,
) -> float | None:
    """Read an energy metric in Wh, falling back to charge * voltage when needed."""
    energy_uwh = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/{energy_attr}", 0)
    if energy_uwh > 0:
        return energy_uwh / 1_000_000.0
    if voltage_uv > 0:
        charge_uah = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/{charge_attr}", 0)
        if charge_uah > 0:
            return (charge_uah * voltage_uv) / 1_000_000_000_000.0
    return None


def _read_capacity_ratio(batt: str) -> tuple[bool, int, int]:
    """Read energy/charge full vs design values for battery health computation."""
    efd = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/energy_full_design", 0)
    ef = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/energy_full", 0)
    has_history = efd > 0
    if efd > 0 and ef > 0:
        return has_history, ef, efd

    cfd = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/charge_full_design", 0)
    cf = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/charge_full", 0)
    if cfd > 0 and cf > 0:
        return has_history, cf, cfd
    return has_history, 0, 0


def _extract_icon_name(batt: str) -> str | None:
    """Extract POWER_SUPPLY_ICON from battery uevent file if present."""
    iev = _read_file(f"{_SYSFS_POWER_SUPPLY}/{batt}/uevent")
    if not iev:
        return None
    for line in iev.splitlines():
        if line.startswith("POWER_SUPPLY_ICON="):
            return line.split("=", 1)[1].strip()
    return None


def _read_battery_entry(batt: str) -> dict:
    """Collect all sysfs metrics for a single battery directory."""
    status = _read_file(f"{_SYSFS_POWER_SUPPLY}/{batt}/status")
    normalized_state = _CHARGE_STATE_MAP.get(status.lower()) if status else None
    voltage_uv = _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/voltage_now", 0)
    has_history, cap_num, cap_den = _read_capacity_ratio(batt)

    return {
        "cap": _read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/capacity"),
        "state": normalized_state,
        "online": bool(_read_int(f"{_SYSFS_POWER_SUPPLY}/{batt}/online", 0)),
        "temp": _read_battery_temp(batt),
        "voltage": (voltage_uv / 1_000_000.0) if voltage_uv > 0 else None,
        "energy_rate": _read_battery_energy_rate(batt, voltage_uv),
        "serial": _read_file(f"{_SYSFS_POWER_SUPPLY}/{batt}/serial_number"),
        "vendor": _read_file(f"{_SYSFS_POWER_SUPPLY}/{batt}/manufacturer"),
        "model": _read_file(f"{_SYSFS_POWER_SUPPLY}/{batt}/model_name"),
        "icon_name": _extract_icon_name(batt),
        "has_history": has_history,
        "cap_num": cap_num,
        "cap_den": cap_den,
        "energy_full": _read_energy_wh(batt, "energy_full", "charge_full", voltage_uv),
        "energy": _read_energy_wh(batt, "energy_now", "charge_now", voltage_uv),
    }


def _finalize_sysfs_result(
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


def _parse_upower_float(val: str, units: tuple[str, ...]) -> float | None:
    """Strip known unit suffixes from a upower field and parse as float."""
    cleaned = val
    for unit in units:
        cleaned = cleaned.replace(unit, "")
    try:
        return float(cleaned.strip())
    except ValueError:
        return None


def _parse_upower_line(raw_line: str, result: dict) -> None:
    """Parse a single `key: value` line from `upower -i` output into result."""
    line = raw_line.strip()
    if ":" not in line:
        return
    key, _, val = line.partition(":")
    key = key.strip().lower().replace("-", " ").replace("_", " ")
    val = val.strip()

    if key == "percentage":
        parsed = _parse_upower_float(val, ("%",))
        if parsed is not None:
            result["percentage"] = int(parsed)
    elif key == "capacity":
        parsed = _parse_upower_float(val, ("%",))
        if parsed is not None:
            result["capacity"] = round(parsed, 1)
    elif key == "has history":
        result["has_history"] = val.lower() == "yes"
    elif key in _UPOWER_FLOAT_UNITS:
        parsed = _parse_upower_float(val, _UPOWER_FLOAT_UNITS[key])
        if parsed is not None:
            result[key.replace(" ", "_")] = parsed
    elif key in _UPOWER_STR_FIELDS:
        result[_UPOWER_STR_FIELDS[key]] = val


class BatteryCollector(MetricCollector):
    """Collects battery info from sysfs power_supply and upower.

    Tries sysfs first (single file reads, no subprocess). Supplements with
    upower for fields like time_to_empty, time_to_full, and capacity.
    """

    __slots__ = ("_interval_ms", "_buffer", "_stats", "_stop_event",
                 "_task", "_sysfs_batteries", "_upower_available",
                 "_upower_checked", "_upower_device", "_upower_device_checked")

    def __init__(self, interval_ms: int = SSE_BATTERY_INTERVAL_MS,
                 history_size: int = 20) -> None:
        super().__init__(interval_ms, history_size, "battery")
        self._sysfs_batteries: list[str] = []
        self._upower_available = False
        self._upower_checked = False
        self._upower_device: str | None = None
        self._upower_device_checked = False

    async def collect(self) -> dict:
        """Return aggregated battery info (dict, not BatteryInfo dataclass,
        for JSON serialization in SSE)."""
        info = self._collect_sysfs()
        upower_info = await asyncio.to_thread(self._collect_upower)
        self._merge_upower_info(info, upower_info)

        state = str(info.get("state") or "unknown").lower()
        info["charging"] = state == "charging"
        info["discharging"] = state == "discharging"
        if info.get("percentage") is not None:
            info["battery_level"] = f"{info['percentage']}%"
        info["battery_state"] = state
        if info.get("capacity") is not None:
            info["battery_capacity_str"] = f"{info['capacity']}%"
        return info

    @staticmethod
    def _merge_upower_info(info: dict, upower_info: dict) -> None:
        """Supplement sysfs info dict with non-null fields from upower."""
        for key, val in upower_info.items():
            if val is None:
                continue
            current = info.get(key)
            if current in (None, "", "unknown") or key in ("time_to_empty", "time_to_full", "capacity"):
                info[key] = val
            elif key == "energy_rate" and (not current or current <= 0):
                info[key] = val

    def _collect_sysfs(self) -> dict:
        """Read all battery-related sysfs entries in one pass."""
        batteries = self._discover_batteries()
        result = _default_sysfs_result()
        if not batteries:
            return result

        total_pct = 0
        pct_count = 0
        cap_num = 0
        cap_den = 0

        for batt in batteries:
            entry = _read_battery_entry(batt)
            if entry["cap"] >= 0:
                total_pct += entry["cap"]
                pct_count += 1
            if entry["state"]:
                result["state"] = entry["state"]
            if entry["online"]:
                result["online"] = True
            result["temperature"] = _max_optional(result["temperature"], entry["temp"])
            result["voltage"] = _max_optional(result["voltage"], entry["voltage"])
            result["energy_rate"] = _max_optional(result["energy_rate"], entry["energy_rate"])
            for field in ("serial", "vendor", "model", "icon_name", "energy_full", "energy"):
                if entry[field]:
                    result[field] = entry[field]
            if entry["has_history"]:
                result["has_history"] = True
            cap_num += entry["cap_num"]
            cap_den += entry["cap_den"]

        return _finalize_sysfs_result(result, total_pct, pct_count, cap_num, cap_den)

    def _discover_batteries(self) -> list[str]:
        """Find battery devices in /sys/class/power_supply."""
        if not os.path.isdir(_SYSFS_POWER_SUPPLY):
            return []
        return [
            name for name in os.listdir(_SYSFS_POWER_SUPPLY)
            if name.startswith(("bat", "qcom-battery")) or "battery" in name.lower()
        ]

    def _ensure_upower_available(self) -> bool:
        """Check and cache whether the `upower` CLI is installed."""
        if not self._upower_checked:
            try:
                subprocess.run(["upower", "--version"], capture_output=True, timeout=2)
                self._upower_available = True
            except (FileNotFoundError, subprocess.TimeoutExpired):
                self._upower_available = False
            self._upower_checked = True
        return self._upower_available

    def _get_upower_device(self) -> str | None:
        """Dynamically detect battery device path in upower."""
        if self._upower_device_checked:
            return self._upower_device
        try:
            out = subprocess.check_output(["upower", "-e"], timeout=3).decode("utf-8")
            for line in out.splitlines():
                line = line.strip()
                if "battery" in line.lower() and "line_power" not in line.lower():
                    self._upower_device = line
                    self._upower_device_checked = True
                    return self._upower_device
        except Exception:
            pass
        self._upower_device = None
        self._upower_device_checked = True
        return None

    def _collect_upower(self) -> dict:
        """Fallback and supplement via upower.

        WARNING: This is a synchronous blocking call that executes external
        subprocesses (`upower`). Never call this directly from an asynchronous
        event loop context; always offload with `await asyncio.to_thread(...)`.
        """
        assert_not_in_running_loop("_collect_upower")

        if not self._ensure_upower_available():
            return {}

        dev = self._get_upower_device()
        if not dev:
            return {}

        try:
            out = subprocess.check_output(
                ["upower", "-i", dev],
                timeout=4, stderr=subprocess.STDOUT,
            ).decode("utf-8", errors="replace")
        except (FileNotFoundError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
            return {}

        result: dict = {}
        for line in out.splitlines():
            _parse_upower_line(line, result)
        return result
