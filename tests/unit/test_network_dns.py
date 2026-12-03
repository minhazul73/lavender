"""Unit tests for DNS configuration parsing and lookup diagnostics."""
import socket
from unittest.mock import patch

from server.services.network.dns import dns_lookup, get_dns_info, get_dns_servers


class TestGetDnsInfo:
    """Tests for get_dns_info across resolver sources."""

    def test_systemd_resolved_orders_current_server_first(self, tmp_path):
        resolvectl_out = (
            "Global\n"
            "       DNS Servers: 8.8.8.8 1.1.1.1\n"
            "        DNS Domain: lan .\n"
            "Link 2 (wlan0)\n"
            "Current DNS Server: 1.1.1.1\n"
            "       DNS Servers: 1.1.1.1 9.9.9.9\n"
            "        DNS Domain: corp.example\n"
        )
        etc_resolv = tmp_path / "etc_resolv.conf"
        etc_resolv.write_text("nameserver 127.0.0.53\nsearch home.arpa\n")

        def fake_exists(path: str) -> bool:
            return path == "/etc/resolv.conf"

        real_open = open

        def fake_open(path: str, *args, **kwargs):
            if path == "/etc/resolv.conf":
                return real_open(etc_resolv, *args, **kwargs)
            return real_open(path, *args, **kwargs)

        with (
            patch("server.services.network.dns.run_command", return_value=(0, resolvectl_out, "")),
            patch("server.services.network.dns.os.path.exists", side_effect=fake_exists),
            patch("builtins.open", side_effect=fake_open),
        ):
            info = get_dns_info()

        assert info["upstream_ips"] == ["1.1.1.1", "8.8.8.8", "9.9.9.9"]
        assert info["has_local_stub"] is True
        assert info["stub_ip"] == "127.0.0.53"
        assert info["resolver_type"] == "systemd-resolved"
        assert info["search_domains"] == ["lan", "corp.example", "home.arpa"]
        assert info["servers"][0]["is_primary"] is True
        assert info["servers"][0]["provider"] == "Cloudflare DNS"
        assert info["servers"][1]["is_primary"] is False
        assert info["servers"][1]["provider"] == "Google Public DNS"

    def test_nmcli_fallback_when_resolved_unavailable(self):
        nmcli_out = (
            "GENERAL.DEVICE:                         eth0\n"
            "IP4.DNS[1]:                             9.9.9.9\n"
            "IP6.DNS[1]:                             2620:fe::fe\n"
        )
        with (
            patch("server.services.network.dns.which", return_value="/usr/bin/nmcli"),
            patch("server.services.network.dns.os.path.exists", return_value=False),
            patch(
                "server.services.network.dns.run_command",
                side_effect=[
                    (1, "", "err"),
                    (1, "", "err"),
                    (0, nmcli_out, ""),
                ],
            ),
        ):
            info = get_dns_info()

        assert info["upstream_ips"] == ["9.9.9.9", "2620:fe::fe"]
        assert info["has_local_stub"] is False
        assert info["stub_ip"] is None
        assert info["resolver_type"] == "direct"
        assert [s["provider"] for s in info["servers"]] == ["Quad9", "Quad9"]

    def test_stub_only_resolv_conf_returns_stub_ip(self, tmp_path):
        etc_resolv = tmp_path / "resolv.conf"
        etc_resolv.write_text("nameserver 127.0.0.53\n")
        real_open = open

        def fake_open(path: str, *args, **kwargs):
            if path == "/etc/resolv.conf":
                return real_open(etc_resolv, *args, **kwargs)
            return real_open(path, *args, **kwargs)

        with (
            patch("server.services.network.dns.which", return_value=None),
            patch("server.services.network.dns.os.path.exists", side_effect=lambda p: p == "/etc/resolv.conf"),
            patch("server.services.network.dns.run_command", return_value=(1, "", "")),
            patch("builtins.open", side_effect=fake_open),
        ):
            info = get_dns_info()
            servers = get_dns_servers()

        assert info["upstream_ips"] == ["127.0.0.53"]
        assert info["has_local_stub"] is True
        assert info["servers"][0]["is_stub"] is True
        assert servers == ["127.0.0.53"]


class TestDnsLookup:
    """Tests for dns_lookup validation and socket handling."""

    def test_rejects_empty_and_invalid_domains(self):
        assert dns_lookup("   ")["success"] is False
        assert dns_lookup("not a domain!")["error"] == "Invalid domain format"

    def test_collects_unique_ipv4_and_ipv6_records(self):
        fake_addrinfo = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
            (socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("93.184.216.34", 0)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2606:2800:220:1:248:1893:25c8:1946", 0, 0, 0)),
        ]
        with patch("server.services.network.dns.socket.getaddrinfo", return_value=fake_addrinfo):
            res = dns_lookup("Example.COM")

        assert res["success"] is True
        assert res["domain"] == "example.com"
        assert res["ipv4"] == ["93.184.216.34"]
        assert res["ipv6"] == ["2606:2800:220:1:248:1893:25c8:1946"]
        assert res["count"] == 2

    def test_handles_gaierror_and_unexpected_errors(self):
        with patch("server.services.network.dns.socket.getaddrinfo", side_effect=socket.gaierror("fail")):
            res = dns_lookup("missing.example")
        assert res["success"] is False
        assert res["error"] == "Domain resolution failed"

        with patch("server.services.network.dns.socket.getaddrinfo", side_effect=RuntimeError("boom")):
            res2 = dns_lookup("example.com")
        assert res2["success"] is False
        assert res2["error"] == "DNS lookup failed"
