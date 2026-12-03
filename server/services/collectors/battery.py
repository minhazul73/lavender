"""
Battery info collector from sysfs power_supply and upower.
"""

from __future__ import annotations

import asyncio
import subprocess
from dataclasses import dataclass

from server.core.config import SSE_BATTERY_INTERVAL_MS
from server.services.collectors.battery_sysfs import (
    collect_sysfs_batteries,
    discover_sysfs_batteries,
)
from server.services.collectors.battery_upower import parse_upower_output
from server.services.live_buffer import MetricCollector
from server.utils.async_safety import assert_not_in_running_loop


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
            if (
                current in (None, "", "unknown")
                or key in ("time_to_empty", "time_to_full", "capacity")
                or (key == "energy_rate" and (not current or current <= 0))
            ):
                info[key] = val

    def _collect_sysfs(self) -> dict:
        """Read all battery-related sysfs entries in one pass."""
        batteries = self._discover_batteries()
        return collect_sysfs_batteries(batteries, _read_file, _read_int)

    def _discover_batteries(self) -> list[str]:
        """Find battery devices in /sys/class/power_supply."""
        return discover_sysfs_batteries()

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

        return parse_upower_output(out)
