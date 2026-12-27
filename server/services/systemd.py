"""
Systemd service management.
"""
import datetime
import json
import re

from server.utils.subprocess import run_command, run_sudo_command

SYSTEMCTL_BIN = "systemctl"
JOURNALCTL_BIN = "journalctl"
SYSTEMD_USER_FLAG = "--user"
SYSTEMD_SERVICE_FLAG = "--type=service"
SYSTEMD_NO_PAGER_FLAG = "--no-pager"
SYSTEMD_ALL_UNITS_ARGS: tuple[str, ...] = (
    "list-units",
    "--all",
    SYSTEMD_NO_PAGER_FLAG,
    "--no-legend",
)
SYSTEMD_SERVICE_LIST_ARGS: tuple[str, ...] = (
    "list-units",
    SYSTEMD_SERVICE_FLAG,
    "--all",
    SYSTEMD_NO_PAGER_FLAG,
    "--no-legend",
)


def list_services(user_only: bool = False, system_only: bool = False) -> list[dict]:
    """
    List systemd services.
    user_only: only user services (systemctl --user)
    system_only: only system services (systemctl, may need sudo)
    If both false: list both user and system.
    """
    results = []

    if not system_only:
        # User services
        code, out, _ = run_command([SYSTEMCTL_BIN, SYSTEMD_USER_FLAG, *SYSTEMD_SERVICE_LIST_ARGS], timeout=15)
        if code == 0:
            for line in out.split("\n"):
                line = line.lstrip("●* ").strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) >= 4:
                    results.append({
                        "name": parts[0],
                        "unit": parts[0],
                        "load_state": parts[1],
                        "load": parts[1],
                        "active_state": parts[2],
                        "active": parts[2],
                        "sub_state": parts[3],
                        "sub": parts[3],
                        "scope": "user",
                    })

    if not user_only:
        # System services — may need sudo for full list
        code, out, _ = run_command([SYSTEMCTL_BIN, *SYSTEMD_SERVICE_LIST_ARGS], timeout=15)
        if code != 0:
            # Try with sudo
            code, out, _ = run_sudo_command([SYSTEMCTL_BIN, *SYSTEMD_SERVICE_LIST_ARGS], timeout=15)
        if code == 0:
            for line in out.split("\n"):
                line = line.lstrip("●* ").strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) >= 4:
                    results.append({
                        "name": parts[0],
                        "unit": parts[0],
                        "load_state": parts[1],
                        "load": parts[1],
                        "active_state": parts[2],
                        "active": parts[2],
                        "sub_state": parts[3],
                        "sub": parts[3],
                        "scope": "system",
                    })

    return results


def get_service_status(service_name: str, user: bool = False) -> dict:
    """Get detailed status for a single service."""
    cmd = (
        [SYSTEMCTL_BIN, SYSTEMD_USER_FLAG, "status", service_name, SYSTEMD_NO_PAGER_FLAG]
        if user
        else [SYSTEMCTL_BIN, "status", service_name, SYSTEMD_NO_PAGER_FLAG]
    )
    _, out, err = run_command(cmd, timeout=15)

    # Try with sudo for system services only if direct failed completely (no output returned)
    if not out.strip() and not user:
        _, sudo_out, sudo_err = run_sudo_command(cmd, timeout=15)
        if sudo_out.strip():
            out, err = sudo_out, sudo_err

    # Parse key info
    info = {
        "name": service_name,
        "user": user,
        "output": out,
        "error": err,
        "active": False,
        "active_state": "inactive",
        "sub_state": "",
        "description": "",
        "unit_file_state": "",
        "since": "",
        "tasks": "",
        "main_pid": None,
        "process_name": "",
        "memory": "",
        "cpu": "",
        "docs": "",
    }

    if out.strip():
        first_line = out.strip().split("\n")[0]
        desc_m = re.search(r"^[●○×*]?\s*[\w\.\@\-]+\s*-\s*(.+)$", first_line)
        if desc_m:
            info["description"] = desc_m.group(1).strip()

    # Parse from output
    for line in out.split("\n"):
        if "Loaded:" in line:
            m = re.search(r";\s*(enabled|disabled|static|masked|indirect|generated)\b", line)
            if m:
                info["unit_file_state"] = m.group(1)
        if "Active:" in line:
            m = re.search(r"Active:\s+([a-zA-Z\-]+)(?:\s+\(([^)]+)\))?(?:;\s*(.+)|(?:\s+since\s+(.+)))?", line)
            if m:
                primary_state = m.group(1).lower()
                info["active_state"] = primary_state
                info["active"] = primary_state == "active"
                if m.group(2):
                    info["sub_state"] = m.group(2).strip()
                since_val = m.group(3) or m.group(4)
                if since_val:
                    info["since"] = since_val.strip()
        m = re.search(r"Main\s+PID:\s+(\d+)(?:\s+\(([^)]+)\))?", line)
        if m:
            info["main_pid"] = int(m.group(1))
            if m.group(2):
                info["process_name"] = m.group(2).strip()
        m = re.search(r"Tasks:\s+(\d+)", line)
        if m:
            info["tasks"] = m.group(1).strip()
        m = re.search(r"Memory:\s+(.+)", line)
        if m:
            info["memory"] = m.group(1).strip()
        m = re.search(r"CPU:\s+(.+)", line)
        if m:
            info["cpu"] = m.group(1).strip()
        m = re.search(r"Docs:\s+(.+)", line)
        if m:
            info["docs"] = m.group(1).strip()

    return info


def get_service_logs(service_name: str, lines: int = 50, user: bool = False) -> str:
    """Get recent logs for a service."""
    cmd = (
        [JOURNALCTL_BIN, SYSTEMD_USER_FLAG, "-u", service_name, "-n", str(lines), SYSTEMD_NO_PAGER_FLAG, "--output=short"]
        if user
        else [JOURNALCTL_BIN, "-u", service_name, "-n", str(lines), SYSTEMD_NO_PAGER_FLAG, "--output=short"]
    )
    code, out, err = run_command(cmd, timeout=15)
    if code != 0 and not user:
        code, out, err = run_sudo_command(cmd, timeout=15)
    if code == 0:
        return out
    return err or "No logs available"


def service_action(service_name: str, action: str, user: bool = False) -> dict:
    """
    Start, stop, restart, or toggle a service.
    action: "start", "stop", "restart", "enable", "disable"
    """
    if user:
        cmd = [SYSTEMCTL_BIN, SYSTEMD_USER_FLAG, action, service_name]
        code, out, err = run_command(cmd, timeout=15)
    else:
        cmd = [SYSTEMCTL_BIN, action, service_name]
        # Try direct first (some operations work without sudo)
        code, out, err = run_command(cmd, timeout=15)
        # If direct failed, try with sudo
        if code != 0:
            code, out, err = run_sudo_command(cmd, timeout=15)

    return {
        "action": action,
        "service": service_name,
        "success": code == 0,
        "output": out,
        "error": err,
    }


def service_toggle_enabled(service_name: str, enable: bool, user: bool = False) -> dict:
    """Enable or disable a service."""
    action = "enable" if enable else "disable"
    return service_action(service_name, action, user)


def get_all_units() -> list[dict]:
    """Get all systemd units (not just active) for the full list."""
    # User units
    units = []
    code, out, _ = run_command([SYSTEMCTL_BIN, SYSTEMD_USER_FLAG, *SYSTEMD_ALL_UNITS_ARGS], timeout=15)
    if code == 0:
        for line in out.split("\n"):
            line = line.lstrip("●* ").strip()
            if not line or line.startswith("UNIT"):
                continue
            parts = line.split()
            if len(parts) >= 4:
                units.append({
                    "name": parts[0],
                    "load": parts[1],
                    "active": parts[2],
                    "sub": parts[3],
                    "scope": "user",
                })

    # System units
    code, out, _ = run_sudo_command([SYSTEMCTL_BIN, *SYSTEMD_ALL_UNITS_ARGS], timeout=15)
    if code == 0:
        for line in out.split("\n"):
            line = line.lstrip("●* ").strip()
            if not line or line.startswith("UNIT"):
                continue
            parts = line.split()
            if len(parts) >= 4:
                units.append({
                    "name": parts[0],
                    "load": parts[1],
                    "active": parts[2],
                    "sub": parts[3],
                    "scope": "system",
                })

    return units


def get_recent_logs(lines: int = 20) -> list[dict]:
    """Get recent system journal entries as structured data."""
    # Use --all to ensure we get oversized fields (previews)
    code, out, _ = run_command(
        [JOURNALCTL_BIN, "-n", str(lines), SYSTEMD_NO_PAGER_FLAG, "--output=json", "--all"],
        timeout=10,
    )
    if code != 0:
        return []

    logs = []
    for raw_line in out.strip().split("\n"):
        if not raw_line:
            continue
        try:
            entry = json.loads(raw_line)
        except Exception:
            continue
        # Extract timestamp
        raw_ts = entry.get("__REALTIME_TIMESTAMP") or entry.get("_SOURCE_REALTIME_TIMESTAMP")
        timestamp = ""
        if raw_ts:
            try:
                us = int(raw_ts)
                if us > 10**12:
                    secs = us / 1_000_000.0
                elif us > 10**9:
                    secs = us / 1_000.0
                else:
                    secs = float(us)
                dt = datetime.datetime.fromtimestamp(secs, tz=datetime.UTC)
                timestamp = dt.isoformat()
            except Exception:
                timestamp = str(raw_ts)
        else:
            timestamp = entry.get("SYSLOG_TIMESTAMP", "")

        message = entry.get("MESSAGE")
        if message is None:
            message = ""
        elif isinstance(message, list):
            # Distinguish arrays of unsigned byte values from arrays of repeated message fields
            if message and all(isinstance(m, int) for m in message):
                # Unsigned byte values: decode using explicit error policy
                try:
                    message = bytes(m % 256 for m in message).decode("utf-8", "replace")
                except Exception:
                    message = " ".join(str(m) for m in message)
            else:
                # Repeated message fields: preserve existing joining behavior
                message = " ".join(str(m) for m in message)
        else:
            message = str(message)

        message = message.strip()
        if len(message) > 200:
            message = message[:200] + "…"

        # Determine severity safely
        try:
            p = entry.get("PRIORITY", 6)
            if isinstance(p, list):
                p = p[0] if p else 6
            priority = int(p)
        except (ValueError, TypeError):
            priority = 6

        level = "info"
        if priority <= 2:
            level = "error"
        elif priority <= 4:
            level = "warning"
        elif priority <= 6:
            level = "info"

        # Determine service from _SYSTEMD_UNIT
        service = entry.get("_SYSTEMD_UNIT", entry.get("SYSLOG_IDENTIFIER", ""))
        if not service:
            service = entry.get("_COMM", "system")

        logs.append({
            "timestamp": timestamp,
            "message": message,
            "service": service,
            "level": level,
        })

    return logs
