"""
DNS configuration and lookup diagnostics.
"""
import os
import re
import socket
import time

from server.services.network.models import DNSInfo, DNSLookupResult, DNSServer
from server.services.network.utils import SYSTEMD_STUB_DNS_IP, get_known_dns_provider, run_command
from server.utils.cmd import which


def _append_unique(target: list[str], items: list[str], ignore: tuple[str, ...] = ()) -> None:
    """Append items to target preserving order and skipping duplicates or ignored values."""
    for item in items:
        if item not in ignore and item not in target:
            target.append(item)


def _parse_systemd_resolved_output(
    output: str,
    raw_servers: list[str],
    search_domains: list[str],
) -> None:
    """Extract DNS servers and search domains from resolvectl/systemd-resolve output."""
    curr_matches = re.findall(r"Current DNS Server:\s*(\S+)", output)
    srv_matches = re.findall(r"DNS Servers:\s*([^\n]+)", output)
    dom_matches = re.findall(r"DNS Domain:\s*([^\n]+)", output)

    for s_line in srv_matches:
        _append_unique(raw_servers, s_line.split())

    for curr in curr_matches:
        if curr in raw_servers:
            raw_servers.remove(curr)
        raw_servers.insert(0, curr)

    for d_line in dom_matches:
        _append_unique(search_domains, d_line.split(), ignore=(".",))


def _parse_systemd_resolved(raw_servers: list[str], search_domains: list[str]) -> None:
    """Query systemd-resolved via resolvectl or systemd-resolve."""
    for cmd in (["resolvectl", "status"], ["systemd-resolve", "--status"]):
        try:
            p_code, p_out, _ = run_command(cmd, timeout=3)
            if p_code != 0 or not p_out:
                continue
            _parse_systemd_resolved_output(p_out, raw_servers, search_domains)
            if raw_servers:
                return
        except Exception:
            pass


def _parse_resolv_conf(
    path: str,
    raw_servers: list[str],
    search_domains: list[str],
    detect_stub: bool = False,
) -> bool:
    """Parse nameserver and search directives from a resolv.conf-formatted file."""
    has_local_stub = False
    if not os.path.exists(path):
        return has_local_stub

    try:
        with open(path) as f:
            for raw_line in f:
                parts = raw_line.strip().split()
                if len(parts) < 2:
                    continue
                directive, rest = parts[0], parts[1:]
                if directive == "nameserver":
                    srv = rest[0]
                    if detect_stub and srv.startswith("127."):
                        has_local_stub = True
                    elif srv not in raw_servers:
                        raw_servers.append(srv)
                elif directive == "search":
                    _append_unique(search_domains, rest, ignore=(".",))
    except Exception:
        pass
    return has_local_stub


def _parse_nmcli_dns(raw_servers: list[str]) -> None:
    """Fallback query for DNS servers via NetworkManager CLI."""
    if not which("nmcli"):
        return
    try:
        code, out, _ = run_command(["nmcli", "dev", "show"], timeout=3)
        if code != 0 or not out:
            return
        for line in out.splitlines():
            if "IP4.DNS" not in line and "IP6.DNS" not in line:
                continue
            parts = line.split(":", 1)
            if len(parts) > 1:
                val = parts[1].strip()
                if val and val not in raw_servers:
                    raw_servers.append(val)
    except Exception:
        pass


def _normalize_stub_servers(
    raw_servers: list[str],
    has_local_stub: bool,
) -> tuple[list[str], bool]:
    """Filter out local loopback stub entries while retaining stub detection state."""
    if any(s.startswith("127.") for s in raw_servers):
        has_local_stub = True
        raw_servers = [s for s in raw_servers if not s.startswith("127.")]

    if not raw_servers and has_local_stub:
        raw_servers = [SYSTEMD_STUB_DNS_IP]

    return raw_servers, has_local_stub


def _build_dns_servers(raw_servers: list[str]) -> list[DNSServer]:
    """Build DNSServer models annotated with provider metadata."""
    return [
        DNSServer(
            ip=ip,
            provider=get_known_dns_provider(ip),
            is_primary=(idx == 0),
            is_stub=ip.startswith("127."),
        )
        for idx, ip in enumerate(raw_servers)
    ]


def get_dns_info() -> dict:
    """
    Get DNS server configuration, discovering upstream servers across
    systemd-resolved, nmcli, resolv.conf, and fallback files.

    Returns:
        Dictionary with DNS server details, upstream IPs, and resolver type
    """
    raw_servers: list[str] = []
    search_domains: list[str] = []

    _parse_systemd_resolved(raw_servers, search_domains)
    _parse_resolv_conf("/run/systemd/resolve/resolv.conf", raw_servers, search_domains)
    if not raw_servers:
        _parse_nmcli_dns(raw_servers)
    has_local_stub = _parse_resolv_conf(
        "/etc/resolv.conf",
        raw_servers,
        search_domains,
        detect_stub=True,
    )

    raw_servers, has_local_stub = _normalize_stub_servers(raw_servers, has_local_stub)

    dns_info = DNSInfo(
        servers=_build_dns_servers(raw_servers),
        upstream_ips=raw_servers,
        has_local_stub=has_local_stub,
        stub_ip=SYSTEMD_STUB_DNS_IP if has_local_stub else None,
        search_domains=search_domains,
        resolver_type="systemd-resolved" if has_local_stub else "direct",
    )

    return dns_info.to_dict()


def get_dns_servers() -> list[str]:
    """
    Backward-compatible DNS list function.

    Returns:
        List of upstream DNS server IP strings
    """
    dns_info = get_dns_info()
    return dns_info.get("upstream_ips", [])


def _lookup_failure(domain: str, start_time: float, error: str) -> dict:
    """Build a failed DNSLookupResult dictionary with elapsed timing."""
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
    return DNSLookupResult(
        domain=domain,
        success=False,
        time_ms=round(elapsed_ms, 1),
        error=error,
        ipv4=[],
        ipv6=[],
        count=0,
    ).to_dict()


def dns_lookup(domain: str = "google.com") -> dict:
    """
    Perform a live DNS lookup diagnostic for a given domain and record latency.

    Args:
        domain: Domain name to resolve

    Returns:
        Dictionary with lookup results including resolved IPs and timing
    """
    domain = domain.strip().lower()
    if not domain:
        return {"domain": domain, "success": False, "error": "Empty domain name"}

    if not re.match(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", domain):
        return {"domain": domain, "success": False, "error": "Invalid domain format"}

    start_time = time.perf_counter()
    try:
        addr_info = socket.getaddrinfo(domain, None)
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        ipv4_records: list[str] = []
        ipv6_records: list[str] = []
        for item in addr_info:
            ip_str = item[4][0]
            if item[0] == socket.AF_INET and ip_str not in ipv4_records:
                ipv4_records.append(ip_str)
            elif item[0] == socket.AF_INET6 and ip_str not in ipv6_records:
                ipv6_records.append(ip_str)

        return DNSLookupResult(
            domain=domain,
            success=True,
            time_ms=round(elapsed_ms, 1),
            ipv4=ipv4_records,
            ipv6=ipv6_records,
            count=len(ipv4_records) + len(ipv6_records),
        ).to_dict()
    except socket.gaierror:
        return _lookup_failure(domain, start_time, "Domain resolution failed")
    except Exception:
        return _lookup_failure(domain, start_time, "DNS lookup failed")
