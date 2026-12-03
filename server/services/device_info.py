"""
System and device information detection service for Lavender.
Dynamically discovers hardware model, OS distribution, kernel, architecture, and hostname.
Avoids hardcoding any specific phone or board model.
"""
import os
import platform
import socket
from collections.abc import Callable
from functools import lru_cache
from typing import Any

from server.core.config import APP_VERSION
from server.core.executor import get_executor

_DEVICETREE_PATHS = (
    "/sys/firmware/devicetree/base/model",
    "/proc/device-tree/model",
)
_DMI_PATHS = (
    "/sys/class/dmi/id/product_name",
    "/sys/devices/virtual/dmi/id/product_name",
    "/sys/class/dmi/id/board_name",
)
_DMI_PLACEHOLDERS = frozenset({
    "none",
    "default string",
    "system product name",
    "to be filled by o.e.m.",
    "o.e.m.",
    "type1productconfigid",
})
_HOSTNAMECTL_PREFIXES = ("hardware model:", "model:", "chassis:")
_OS_RELEASE_PATHS = ("/etc/os-release", "/usr/lib/os-release")


def _read_kv_file_value(path: str, prefix: str) -> str | None:
    """Read a stripped, unquoted value for a matching key prefix in a text file."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = raw_line.strip()
                if line.startswith(prefix):
                    val = line.split("=", 1)[1].strip().strip("\"'")
                    if val:
                        return val
    except Exception:
        pass
    return None


def _probe_devicetree() -> str | None:
    """Probe Linux Device Tree model string (ARM smartphones and SBCs)."""
    for dt_path in _DEVICETREE_PATHS:
        if not os.path.exists(dt_path):
            continue
        try:
            with open(dt_path, "rb") as f:
                val = f.read().decode("utf-8", errors="ignore").strip().rstrip("\x00")
            if val:
                return val
        except Exception:
            pass
    return None


def _probe_deviceinfo() -> str | None:
    """Probe postmarketOS / Alpine deviceinfo_name."""
    return _read_kv_file_value("/etc/deviceinfo", "deviceinfo_name=")


def _clean_dmi_model_name(val: str) -> str:
    """Remove duplicated trailing model segments such as `Model_Model`."""
    if "_" in val:
        parts = val.split("_")
        if len(parts) == 2 and parts[0].endswith(parts[1]):
            return parts[0]
    return val


def _probe_dmi() -> str | None:
    """Probe DMI/SMBIOS product or board name for x86 systems."""
    for dmi_path in _DMI_PATHS:
        if not os.path.exists(dmi_path):
            continue
        try:
            with open(dmi_path, encoding="utf-8", errors="ignore") as f:
                val = f.read().strip()
            if val and val.lower() not in _DMI_PLACEHOLDERS:
                return _clean_dmi_model_name(val)
        except Exception:
            pass
    return None


def _probe_hostnamectl() -> str | None:
    """Probe systemd hostnamectl output for hardware model."""
    try:
        res = get_executor().run_sync(["hostnamectl"], timeout=1.5)
        if res.returncode != 0 or not res.stdout:
            return None
        for raw_line in res.stdout.splitlines():
            line_str = raw_line.strip()
            lowered = line_str.lower()
            if any(lowered.startswith(prefix) for prefix in _HOSTNAMECTL_PREFIXES):
                val = line_str.split(":", 1)[1].strip()
                if val and val.lower() not in ("none", "unknown"):
                    return val
    except Exception:
        pass
    return None


def _probe_machine_info() -> str | None:
    """Probe systemd /etc/machine-info PRETTY_HOSTNAME."""
    return _read_kv_file_value("/etc/machine-info", "PRETTY_HOSTNAME=")


def _probe_hostname() -> str | None:
    """Fallback to non-localhost socket hostname."""
    try:
        host = socket.gethostname()
        if host and host not in ("localhost", "localhost.localdomain"):
            return host
    except Exception:
        pass
    return None


_MODEL_PROBES: tuple[Callable[[], str | None], ...] = (
    _probe_devicetree,
    _probe_deviceinfo,
    _probe_dmi,
    _probe_hostnamectl,
    _probe_machine_info,
    _probe_hostname,
)


def get_device_model() -> str:
    """
    Retrieve the hardware/board device model.
    Priority order:
    1. Linux Device Tree (ARM mobile/smartphones like Redmi Note 7, SBCs):
       /sys/firmware/devicetree/base/model or /proc/device-tree/model
    2. postmarketOS / Alpine deviceinfo:
       /etc/deviceinfo (deviceinfo_name)
    3. DMI/SMBIOS product name (x86_64 laptops, PCs, servers):
       /sys/class/dmi/id/product_name or /sys/devices/virtual/dmi/id/product_name
    4. hostnamectl (Hardware Model / Model)
    5. /etc/machine-info (PRETTY_HOSTNAME)
    6. System hostname / generic fallback
    """
    for probe in _MODEL_PROBES:
        result = probe()
        if result:
            return result
    return platform.node() or "Linux Device"


def get_os_info() -> dict[str, str]:
    """
    Retrieve OS distribution details.
    Parses /etc/os-release or /usr/lib/os-release.
    """
    data: dict[str, str] = {}
    for rel_path in _OS_RELEASE_PATHS:
        if os.path.exists(rel_path):
            try:
                with open(rel_path, encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if "=" in line and not line.startswith("#"):
                            k, v = line.split("=", 1)
                            data[k.strip()] = v.strip().strip("\"'")
                if data:
                    break
            except Exception:
                pass

    name = data.get("NAME") or platform.system() or "Linux"
    pretty_name = data.get("PRETTY_NAME") or name
    version_id = data.get("VERSION_ID") or data.get("VERSION") or ""
    os_id = data.get("ID") or name.lower()

    return {
        "name": name,
        "pretty_name": pretty_name,
        "version": version_id,
        "id": os_id,
    }


@lru_cache(maxsize=1)
def get_system_info() -> dict[str, Any]:
    """
    Get cached system and device metadata for templates and API responses.
    Result is cached since hardware model, OS name, and architecture do not
    change during runtime.
    """
    model = get_device_model()
    os_info = get_os_info()

    return {
        "model": model,
        "os_name": os_info["name"],
        "os_pretty": os_info["pretty_name"],
        "os_version": os_info["version"],
        "os_id": os_info["id"],
        "kernel": platform.release(),
        "arch": platform.machine(),
        "hostname": socket.gethostname(),
        "app_version": APP_VERSION,
    }
