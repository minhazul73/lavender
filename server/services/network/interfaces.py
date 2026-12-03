"""
Network interface and IP address management.
"""
import json
import os
import re

from server.services.network.models import InterfaceStats, NetworkInterface
from server.services.network.utils import format_bytes, run_command

_CATEGORY_PRIORITY = {
    "wireless": 20,
    "loopback": 40,
    "bridge": 60,
    "virtual": 70,
}

_ZERO_MAC = "00:00:00:00:00:00"
_SYSFS_NET_DIR = "/sys/class/net"


def _read_sysfs_str(path: str) -> str | None:
    """Read and strip a sysfs text file, returning None on failure."""
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return None


def _read_sysfs_int(path: str, default: int = 0) -> int:
    """Read an integer from a sysfs file, returning default on failure."""
    val = _read_sysfs_str(path)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _parse_json_gateways() -> list[dict]:
    """Parse default gateways from `ip -j route show default`."""
    code, out, _ = run_command(["ip", "-j", "route", "show", "default"], timeout=3)
    if code != 0 or not out.strip().startswith("["):
        return []
    try:
        routes = json.loads(out)
    except Exception:
        return []

    gateways = []
    for route in routes:
        gw = route.get("gateway")
        dev = route.get("dev")
        if gw and dev:
            gateways.append({
                "gateway": gw,
                "interface": dev,
                "protocol": route.get("protocol", "static"),
                "metric": route.get("metric", 0),
                "prefsrc": route.get("prefsrc", ""),
            })
    return gateways


def _parse_text_gateways() -> list[dict]:
    """Parse default gateways from plain-text `ip route show default`."""
    code, out, _ = run_command(["ip", "route", "show", "default"], timeout=3)
    if code != 0:
        return []

    gateways = []
    for raw_line in out.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.match(r"default\s+via\s+(\S+)\s+dev\s+(\S+)", line)
        if match:
            gateways.append({
                "gateway": match.group(1),
                "interface": match.group(2),
                "protocol": "dhcp" if "dhcp" in line else "static",
                "metric": 0,
                "prefsrc": "",
            })
    return gateways


def get_gateways() -> list[dict]:
    """
    Get network default gateways and route details.

    Returns:
        List of gateway dictionaries with gateway IP, interface, protocol, metric, and prefsrc.
    """
    return _parse_json_gateways() or _parse_text_gateways()


def _determine_interface_category(name: str, link_type: str | None = None) -> str:
    """Determine the category of a network interface based on name and sysfs."""
    if name == "lo" or link_type == "loopback":
        return "loopback"
    if (
        os.path.exists(f"{_SYSFS_NET_DIR}/{name}/wireless")
        or os.path.exists(f"{_SYSFS_NET_DIR}/{name}/phy80211")
        or name.startswith(("wlan", "wlp", "wlo", "ra"))
    ):
        return "wireless"
    if name.startswith(("wwan", "rmnet", "cdc-wdm")):
        return "cellular"
    if (
        os.path.exists(f"{_SYSFS_NET_DIR}/{name}/bridge")
        or name == "docker0"
        or name.startswith("br-")
    ):
        return "bridge"
    if name.startswith(("veth", "tun", "tap", "wg", "tailscale", "dummy")):
        return "virtual"
    return "ethernet"


def _read_interface_stats(name: str) -> InterfaceStats:
    """Read interface statistics from sysfs."""
    stats = InterfaceStats()
    stat_path = f"{_SYSFS_NET_DIR}/{name}/statistics"
    if os.path.exists(stat_path):
        for key in ("rx_bytes", "tx_bytes", "rx_packets", "tx_packets", "rx_errors", "tx_errors"):
            setattr(stats, key, _read_sysfs_int(os.path.join(stat_path, key), 0))
    return stats


def _read_interface_speed(name: str) -> str:
    """Read interface speed from sysfs."""
    s_val = _read_sysfs_int(f"{_SYSFS_NET_DIR}/{name}/speed", 0)
    if 0 < s_val < 1_000_000:
        return f"{s_val} Mbps"
    return ""


def _parse_json_addresses(addr_info: list[dict]) -> tuple[list[str], list[dict], list[dict]]:
    """Extract flat CIDR list, IPv4 records, and IPv6 records from iproute2 addr_info."""
    ipv4_list: list[dict] = []
    ipv6_list: list[dict] = []
    flat_addresses: list[str] = []

    for addr in addr_info:
        local_ip = addr.get("local")
        if not local_ip:
            continue
        prefix = addr.get("prefixlen")
        cidr = f"{local_ip}/{prefix}" if prefix is not None else local_ip
        flat_addresses.append(cidr)

        family = addr.get("family")
        if family == "inet":
            ipv4_list.append({
                "address": local_ip,
                "cidr": cidr,
                "broadcast": addr.get("broadcast"),
                "scope": addr.get("scope", "global"),
            })
        elif family == "inet6":
            ipv6_list.append({
                "address": local_ip,
                "cidr": cidr,
                "scope": addr.get("scope", "link"),
            })

    return flat_addresses, ipv4_list, ipv6_list


def _parse_flags_and_state(item: dict) -> tuple[list[str], str, bool]:
    """Resolve interface flags, normalized operational state, and up status."""
    flags = item.get("flags", [])
    raw_state = item.get("operstate", "UNKNOWN").upper()
    state = "UP" if raw_state == "UNKNOWN" and "UP" in flags else raw_state
    is_up = "UP" in flags and state != "DOWN"
    return flags, state, is_up


def _parse_mac_address(name: str, raw_mac: str | None) -> str | None:
    """Normalize MAC address, suppressing loopback and all-zero addresses."""
    if not raw_mac or raw_mac == _ZERO_MAC or name == "lo":
        return None
    return raw_mac


def _parse_json_interface(item: dict, default_dev: str | None) -> dict | None:
    """Convert one `ip -j addr show` entry into an interface dictionary."""
    name = item.get("ifname", "")
    if not name:
        return None

    category = _determine_interface_category(name, item.get("link_type"))
    mac = _parse_mac_address(name, item.get("address"))
    mtu = item.get("mtu", 0) or _read_sysfs_int(f"{_SYSFS_NET_DIR}/{name}/mtu", 0)
    flags, state, is_up = _parse_flags_and_state(item)
    flat_addresses, ipv4_list, ipv6_list = _parse_json_addresses(item.get("addr_info", []))
    stats = _read_interface_stats(name)
    speed_str = _read_interface_speed(name)

    return NetworkInterface(
        name=name,
        type=category,
        category=category,
        state=state,
        is_up=is_up,
        is_default=(name == default_dev),
        mac=mac,
        mtu=mtu,
        speed=speed_str or None,
        flags=flags,
        addresses=flat_addresses,
        ipv4=ipv4_list,
        ipv6=ipv6_list,
        rx_bytes_fmt=format_bytes(stats.rx_bytes),
        tx_bytes_fmt=format_bytes(stats.tx_bytes),
        stats=stats,
    ).to_dict()


def _parse_ip_json_interfaces(default_dev: str | None) -> list[dict]:
    """Collect interface details via `ip -j addr show`."""
    code, out, _ = run_command(["ip", "-j", "addr", "show"], timeout=5)
    if code != 0 or not out.strip().startswith("["):
        return []
    try:
        raw_list = json.loads(out)
        interfaces = []
        for item in raw_list:
            parsed = _parse_json_interface(item, default_dev)
            if parsed is not None:
                interfaces.append(parsed)
        return interfaces
    except Exception:
        return []


def _attach_ip_o_addresses(interfaces: list[dict]) -> None:
    """Populate IP addresses on sysfs-discovered interfaces from `ip -o addr show`."""
    code, out, _ = run_command(["ip", "-o", "addr", "show"], timeout=5)
    if code != 0:
        return

    iface_map = {iface["name"]: iface for iface in interfaces}
    for line in out.splitlines():
        match = re.match(r"^\d+:\s+(\S+)\s+(inet6?)\s+(\S+)", line.strip())
        if not match:
            continue
        iface_name, family, ip_cidr = match.group(1), match.group(2), match.group(3)
        cur = iface_map.get(iface_name)
        if cur is None:
            continue
        if ip_cidr not in cur["addresses"]:
            cur["addresses"].append(ip_cidr)
        ip_clean = ip_cidr.split("/")[0]
        if family == "inet":
            cur["ipv4"].append({"address": ip_clean, "cidr": ip_cidr, "scope": "global"})
        else:
            cur["ipv6"].append({"address": ip_clean, "cidr": ip_cidr, "scope": "link"})


def _collect_sysfs_interfaces(default_dev: str | None) -> list[dict]:
    """Fallback interface discovery from /sys/class/net and `ip -o addr show`."""
    if not os.path.exists(_SYSFS_NET_DIR):
        return []

    interfaces: list[dict] = []
    for name in os.listdir(_SYSFS_NET_DIR):
        category = _determine_interface_category(name)
        mtu = _read_sysfs_int(f"{_SYSFS_NET_DIR}/{name}/mtu", 0)
        raw_state = _read_sysfs_str(f"{_SYSFS_NET_DIR}/{name}/operstate")
        state = raw_state.upper() if raw_state else "DOWN"
        mac = _parse_mac_address(name, _read_sysfs_str(f"{_SYSFS_NET_DIR}/{name}/address"))
        stats = _read_interface_stats(name)

        interfaces.append(NetworkInterface(
            name=name,
            type=category,
            category=category,
            state=state,
            is_up=(state == "UP"),
            is_default=(name == default_dev),
            mac=mac,
            mtu=mtu,
            speed=None,
            flags=["UP"] if state == "UP" else [],
            rx_bytes_fmt=format_bytes(stats.rx_bytes),
            tx_bytes_fmt=format_bytes(stats.tx_bytes),
            stats=stats,
        ).to_dict())

    _attach_ip_o_addresses(interfaces)
    return interfaces


def _interface_sort_key(iface: dict) -> tuple[int, str]:
    """Return sort key prioritizing default, wireless, and wired interfaces over virtual."""
    name = iface.get("name", "")
    category = iface.get("category", "")
    if name.startswith("tailscale"):
        score = 80
    elif iface.get("is_default"):
        score = 10
    elif category == "ethernet":
        score = 25 if iface.get("is_up") else 30
    else:
        score = _CATEGORY_PRIORITY.get(category, 100)
    return (score, name)


def get_ip_addresses() -> list[dict]:
    """
    Get detailed network interfaces with accurate MTU, type, MAC, IP addresses,
    and RX/TX statistics.

    Returns:
        List of interface dictionaries sorted by priority
    """
    gateways = get_gateways()
    default_dev = gateways[0].get("interface") if gateways else None

    interfaces = _parse_ip_json_interfaces(default_dev)
    if not interfaces:
        interfaces = _collect_sysfs_interfaces(default_dev)

    interfaces.sort(key=_interface_sort_key)
    return interfaces
