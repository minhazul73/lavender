"""
Utility functions for network service.
"""
import json
from pathlib import Path

from server.core.executor import get_executor

LOOPBACK_ADDR = "127.0.0.1"
SYSTEMD_STUB_DNS_IP = "127.0.0.53"

_NETWORK_CATALOG_PATH = Path(__file__).with_name("dns_providers.json")


def _load_network_catalog(
    path: Path = _NETWORK_CATALOG_PATH,
) -> tuple[tuple[str, ...], str, tuple[tuple[frozenset[str], str], ...]]:
    """Load default ping targets and well-known public DNS provider mappings."""
    data = json.loads(path.read_text(encoding="utf-8"))
    ping_targets = tuple(str(target) for target in data["default_ping_targets"])
    default_target = str(data["default_ping_target"])
    providers = tuple(
        (frozenset(str(addr) for addr in addresses), str(provider))
        for provider, addresses in data["providers"].items()
    )
    return ping_targets, default_target, providers


DEFAULT_PING_TARGETS, DEFAULT_PING_TARGET, KNOWN_DNS_PROVIDERS = _load_network_catalog()

PRIVATE_IP_PREFIXES: tuple[str, ...] = (
    "192.168.",
    "10.",
    "172.16.",
    "172.17.",
    "172.18.",
    "172.19.",
    "172.2",
    "172.30.",
    "172.31.",
)


def run_command(cmd: list[str], timeout: int = 30) -> tuple[int, str, str]:
    """
    Execute a shell command and return the result.

    Args:
        cmd: Command to execute as list of strings
        timeout: Maximum execution time in seconds

    Returns:
        Tuple of (exit_code, stdout, stderr)
    """
    res = get_executor().run_sync(cmd, timeout=float(timeout))
    return res.returncode, res.stdout, res.stderr


def format_bytes(bytes_count: int) -> str:
    """
    Format bytes into human readable string (KB, MB, GB).

    Args:
        bytes_count: Number of bytes to format

    Returns:
        Formatted string with unit
    """
    if bytes_count <= 0:
        return "0 B"
    val = float(bytes_count)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if val < 1024.0:
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.1f} PB"


def get_known_dns_provider(ip: str) -> str:
    """
    Identify well-known DNS provider names from IP.

    Args:
        ip: IP address to identify

    Returns:
        Provider name or "Unknown"
    """
    if not ip:
        return "Unknown"
    if ip.startswith("127.") or ip == "::1":
        return "Local Stub Resolver"
    for addresses, provider in KNOWN_DNS_PROVIDERS:
        if ip in addresses:
            return provider
    if ip.startswith(PRIVATE_IP_PREFIXES):
        return "Local Router / Gateway"
    return "ISP / Custom DNS"
