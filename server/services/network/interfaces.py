"""
Network interface and IP address management.
"""
import json
import os
import re

from server.services.network.interface_parsers import (
    SYSFS_NET_DIR,
    determine_interface_category,
    interface_sort_key,
    parse_flags_and_state,
    parse_json_addresses,
    parse_json_interface,
    parse_mac_address,
    read_interface_stats,
    read_sysfs_int,
    read_sysfs_str,
)
from server.services.network.models import NetworkInterface
from server.services.network.utils import format_bytes, run_command

_SYSFS_NET_DIR = SYSFS_NET_DIR
_determine_interface_category = determine_interface_category
_parse_flags_and_state = parse_flags_and_state
_parse_json_addresses = parse_json_addresses
_parse_mac_address = parse_mac_address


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


def _parse_ip_json_interfaces(default_dev: str | None) -> list[dict]:
    """Collect interface details via `ip -j addr show`."""
    code, out, _ = run_command(["ip", "-j", "addr", "show"], timeout=5)
    if code != 0 or not out.strip().startswith("["):
        return []
    try:
        raw_list = json.loads(out)
        interfaces = []
        for item in raw_list:
            parsed = parse_json_interface(item, default_dev, _SYSFS_NET_DIR)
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
        category = determine_interface_category(name, sysfs_net_dir=_SYSFS_NET_DIR)
        mtu = read_sysfs_int(f"{_SYSFS_NET_DIR}/{name}/mtu", 0)
        raw_state = read_sysfs_str(f"{_SYSFS_NET_DIR}/{name}/operstate")
        state = raw_state.upper() if raw_state else "DOWN"
        mac = parse_mac_address(name, read_sysfs_str(f"{_SYSFS_NET_DIR}/{name}/address"))
        stats = read_interface_stats(name, _SYSFS_NET_DIR)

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

    interfaces.sort(key=interface_sort_key)
    return interfaces
