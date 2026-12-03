"""
Low-level sysfs and iproute2 parsing helpers for network interfaces.
"""
import os

from server.services.network.models import InterfaceStats, NetworkInterface
from server.services.network.utils import format_bytes

SYSFS_NET_DIR = "/sys/class/net"
_ZERO_MAC = "00:00:00:00:00:00"

_CATEGORY_PRIORITY = {
    "wireless": 20,
    "loopback": 40,
    "bridge": 60,
    "virtual": 70,
}


def read_sysfs_str(path: str) -> str | None:
    """Read and strip a sysfs text file, returning None on failure."""
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return None


def read_sysfs_int(path: str, default: int = 0) -> int:
    """Read an integer from a sysfs file, returning default on failure."""
    val = read_sysfs_str(path)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def determine_interface_category(
    name: str,
    link_type: str | None = None,
    sysfs_net_dir: str = SYSFS_NET_DIR,
) -> str:
    """Determine the category of a network interface based on name and sysfs."""
    if name == "lo" or link_type == "loopback":
        return "loopback"
    if (
        os.path.exists(f"{sysfs_net_dir}/{name}/wireless")
        or os.path.exists(f"{sysfs_net_dir}/{name}/phy80211")
        or name.startswith(("wlan", "wlp", "wlo", "ra"))
    ):
        return "wireless"
    if name.startswith(("wwan", "rmnet", "cdc-wdm")):
        return "cellular"
    if (
        os.path.exists(f"{sysfs_net_dir}/{name}/bridge")
        or name == "docker0"
        or name.startswith("br-")
    ):
        return "bridge"
    if name.startswith(("veth", "tun", "tap", "wg", "tailscale", "dummy")):
        return "virtual"
    return "ethernet"


def read_interface_stats(name: str, sysfs_net_dir: str = SYSFS_NET_DIR) -> InterfaceStats:
    """Read interface statistics from sysfs."""
    stats = InterfaceStats()
    stat_path = f"{sysfs_net_dir}/{name}/statistics"
    if os.path.exists(stat_path):
        for key in ("rx_bytes", "tx_bytes", "rx_packets", "tx_packets", "rx_errors", "tx_errors"):
            setattr(stats, key, read_sysfs_int(os.path.join(stat_path, key), 0))
    return stats


def read_interface_speed(name: str, sysfs_net_dir: str = SYSFS_NET_DIR) -> str:
    """Read interface speed from sysfs."""
    s_val = read_sysfs_int(f"{sysfs_net_dir}/{name}/speed", 0)
    if 0 < s_val < 1_000_000:
        return f"{s_val} Mbps"
    return ""


def parse_json_addresses(addr_info: list[dict]) -> tuple[list[str], list[dict], list[dict]]:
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


def parse_flags_and_state(item: dict) -> tuple[list[str], str, bool]:
    """Resolve interface flags, normalized operational state, and up status."""
    flags = item.get("flags", [])
    raw_state = item.get("operstate", "UNKNOWN").upper()
    state = "UP" if raw_state == "UNKNOWN" and "UP" in flags else raw_state
    is_up = "UP" in flags and state != "DOWN"
    return flags, state, is_up


def parse_mac_address(name: str, raw_mac: str | None) -> str | None:
    """Normalize MAC address, suppressing loopback and all-zero addresses."""
    if not raw_mac or raw_mac == _ZERO_MAC or name == "lo":
        return None
    return raw_mac


def parse_json_interface(
    item: dict,
    default_dev: str | None,
    sysfs_net_dir: str = SYSFS_NET_DIR,
) -> dict | None:
    """Convert one `ip -j addr show` entry into an interface dictionary."""
    name = item.get("ifname", "")
    if not name:
        return None

    category = determine_interface_category(name, item.get("link_type"), sysfs_net_dir)
    mac = parse_mac_address(name, item.get("address"))
    mtu = item.get("mtu", 0) or read_sysfs_int(f"{sysfs_net_dir}/{name}/mtu", 0)
    flags, state, is_up = parse_flags_and_state(item)
    flat_addresses, ipv4_list, ipv6_list = parse_json_addresses(item.get("addr_info", []))
    stats = read_interface_stats(name, sysfs_net_dir)
    speed_str = read_interface_speed(name, sysfs_net_dir)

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


def interface_sort_key(iface: dict) -> tuple[int, str]:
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
