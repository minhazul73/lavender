import json
from unittest.mock import patch

from server.services.network import get_gateways, get_ip_addresses
from server.services.network.interfaces import (
    _determine_interface_category,
    _parse_flags_and_state,
    _parse_json_addresses,
    _parse_mac_address,
)


class TestNetworkServicesTailscaleDeprioritization:
    """Test interface sorting and Tailscale deprioritization in network services."""

    def test_get_ip_addresses_deprioritizes_tailscale(self):
        """Test that get_ip_addresses sorts Tailscale lower than WiFi, Ethernet, etc."""
        raw_ip_json = json.dumps([
            {
                "ifname": "tailscale0",
                "link_type": "none",
                "operstate": "UP",
                "address": "00:00:00:00:00:00",
                "addr_info": [{"family": "inet", "local": "100.64.0.1", "prefixlen": 32, "scope": "global"}],
                "stats64": {"rx": {"bytes": 100}, "tx": {"bytes": 200}},
            },
            {
                "ifname": "wlan0",
                "link_type": "ether",
                "operstate": "UP",
                "address": "aa:bb:cc:dd:ee:01",
                "addr_info": [{"family": "inet", "local": "192.168.1.50", "prefixlen": 24, "scope": "global"}],
                "stats64": {"rx": {"bytes": 10000}, "tx": {"bytes": 20000}},
            },
            {
                "ifname": "eth0",
                "link_type": "ether",
                "operstate": "UP",
                "address": "aa:bb:cc:dd:ee:02",
                "addr_info": [{"family": "inet", "local": "10.0.0.5", "prefixlen": 24, "scope": "global"}],
                "stats64": {"rx": {"bytes": 5000}, "tx": {"bytes": 5000}},
            },
        ])

        with patch("server.services.network.interfaces.get_gateways", return_value=[{"interface": "wlan0", "gateway": "192.168.1.1"}]):
            with patch("server.services.network.interfaces.run_command", return_value=(0, raw_ip_json, "")):
                result = get_ip_addresses()
                names = [i["name"] for i in result]
                assert names[0] == "wlan0"
                assert names[1] == "eth0"
                assert names[2] == "tailscale0"
                tailscale_iface = next(i for i in result if i["name"] == "tailscale0")
                assert tailscale_iface["category"] == "virtual"
                assert tailscale_iface["mac"] is None


class TestNetworkInterfaceParsers:
    """Unit tests for modular network interface and gateway parsers."""

    def test_get_gateways_json_and_text_fallback(self):
        json_routes = json.dumps([
            {"gateway": "192.168.1.1", "dev": "wlan0", "protocol": "dhcp", "metric": 600, "prefsrc": "192.168.1.50"},
            {"dev": "eth0"},  # missing gateway -> skipped
        ])
        with patch("server.services.network.interfaces.run_command", return_value=(0, json_routes, "")):
            gws = get_gateways()
        assert gws == [{
            "gateway": "192.168.1.1",
            "interface": "wlan0",
            "protocol": "dhcp",
            "metric": 600,
            "prefsrc": "192.168.1.50",
        }]

        text_routes = "default via 10.0.0.1 dev eth0 proto dhcp metric 100\n"
        with patch(
            "server.services.network.interfaces.run_command",
            side_effect=[(1, "", "unsupported"), (0, text_routes, "")],
        ):
            gws_fallback = get_gateways()
        assert gws_fallback == [{
            "gateway": "10.0.0.1",
            "interface": "eth0",
            "protocol": "dhcp",
            "metric": 0,
            "prefsrc": "",
        }]

    def test_parse_json_addresses_and_flags(self):
        flat, ipv4, ipv6 = _parse_json_addresses([
            {"family": "inet", "local": "192.168.1.10", "prefixlen": 24, "broadcast": "192.168.1.255"},
            {"family": "inet6", "local": "fe80::1", "prefixlen": 64},
            {"family": "inet"},  # missing local -> skipped
        ])
        assert flat == ["192.168.1.10/24", "fe80::1/64"]
        assert ipv4 == [{"address": "192.168.1.10", "cidr": "192.168.1.10/24", "broadcast": "192.168.1.255", "scope": "global"}]
        assert ipv6 == [{"address": "fe80::1", "cidr": "fe80::1/64", "scope": "link"}]

        flags, state, is_up = _parse_flags_and_state({"flags": ["UP", "LOWER_UP"], "operstate": "UNKNOWN"})
        assert flags == ["UP", "LOWER_UP"]
        assert state == "UP"
        assert is_up is True

        assert _parse_mac_address("lo", "aa:bb:cc:dd:ee:ff") is None
        assert _parse_mac_address("eth0", "00:00:00:00:00:00") is None
        assert _parse_mac_address("eth0", "aa:bb:cc:dd:ee:ff") == "aa:bb:cc:dd:ee:ff"

    def test_sysfs_fallback_and_category_detection(self, tmp_path):
        net_dir = tmp_path / "net"
        lo_dir = net_dir / "lo"
        eth_dir = net_dir / "eth0"
        (lo_dir / "statistics").mkdir(parents=True)
        (eth_dir / "statistics").mkdir(parents=True)
        (lo_dir / "mtu").write_text("65536\n")
        (lo_dir / "operstate").write_text("unknown\n")
        (eth_dir / "mtu").write_text("1500\n")
        (eth_dir / "operstate").write_text("up\n")
        (eth_dir / "address").write_text("11:22:33:44:55:66\n")
        (eth_dir / "statistics" / "rx_bytes").write_text("2048\n")

        ip_o_out = "1: lo    inet 127.0.0.1/8 scope host lo\n2: eth0    inet 10.0.0.2/24 brd 10.0.0.255 scope global eth0\n2: eth0    inet6 fe80::2/64 scope link\n"

        with (
            patch("server.services.network.interfaces._SYSFS_NET_DIR", str(net_dir)),
            patch("server.services.network.interfaces.get_gateways", return_value=[{"interface": "eth0"}]),
            patch(
                "server.services.network.interfaces.run_command",
                side_effect=[(1, "", "no json"), (0, ip_o_out, "")],
            ),
        ):
            result = get_ip_addresses()

        assert [iface["name"] for iface in result] == ["eth0", "lo"]
        eth0 = result[0]
        assert eth0["is_default"] is True
        assert eth0["is_up"] is True
        assert eth0["mac"] == "11:22:33:44:55:66"
        assert eth0["mtu"] == 1500
        assert eth0["addresses"] == ["10.0.0.2/24", "fe80::2/64"]
        assert eth0["rx_bytes_fmt"] == "2.0 KB"
        assert _determine_interface_category("br-lan") == "bridge"
        assert _determine_interface_category("wwan0") == "cellular"


class TestNetworkConstantsAndDiagnostics:
    """Unit tests for centralized network IP constants and lookup helpers."""

    def test_known_dns_provider_mappings(self):
        from server.services.network.utils import (
            DEFAULT_PING_TARGET,
            DEFAULT_PING_TARGETS,
            LOOPBACK_ADDR,
            SYSTEMD_STUB_DNS_IP,
            get_known_dns_provider,
        )

        assert DEFAULT_PING_TARGET in DEFAULT_PING_TARGETS
        assert get_known_dns_provider("") == "Unknown"
        assert get_known_dns_provider(LOOPBACK_ADDR) == "Local Stub Resolver"
        assert get_known_dns_provider(SYSTEMD_STUB_DNS_IP) == "Local Stub Resolver"
        assert get_known_dns_provider("::1") == "Local Stub Resolver"
        assert get_known_dns_provider("1.1.1.1") == "Cloudflare DNS"
        assert get_known_dns_provider("8.8.8.8") == "Google Public DNS"
        assert get_known_dns_provider("9.9.9.9") == "Quad9"
        assert get_known_dns_provider("208.67.222.222") == "OpenDNS"
        assert get_known_dns_provider("94.140.14.14") == "AdGuard DNS"
        assert get_known_dns_provider("192.168.1.1") == "Local Router / Gateway"
        assert get_known_dns_provider("203.0.113.10") == "ISP / Custom DNS"

    def test_ping_test_defaults_to_configured_target(self):
        from server.services.network.diagnostics import ping_test
        from server.services.network.utils import DEFAULT_PING_TARGET

        ping_out = (
            "3 packets transmitted, 3 received, 0% packet loss, time 2003ms\n"
            "rtt min/avg/max/mdev = 10.1/12.3/15.0/2.0 ms\n"
        )
        with patch("server.services.network.diagnostics.run_command", return_value=(0, ping_out, "")) as mock_run:
            result = ping_test("   ", count=3)

        assert result["target"] == DEFAULT_PING_TARGET
        assert result["success"] is True
        assert result["avg_latency"] == 12.3
        assert mock_run.call_args.args[0][-1] == DEFAULT_PING_TARGET

    def test_try_nmcli_populates_active_wifi_without_interface_arg(self):
        from server.services.network.models import WiFiInfo
        from server.services.network.wifi import _try_nmcli

        nmcli_out = (
            "yes:Home\\:Net:AA\\:BB\\:CC\\:DD\\:EE\\:FF:Infra:6:2437 MHz:130 Mbit/s:78:WPA2\n"
            "no:GuestNet:11\\:22\\:33\\:44\\:55\\:66:Infra:1:2412 MHz:65 Mbit/s:45:\n"
        )
        wifi_info = WiFiInfo()
        with (
            patch("server.services.network.wifi.which", return_value="/usr/bin/nmcli"),
            patch("server.services.network.wifi.run_command", return_value=(0, nmcli_out, "")),
        ):
            _try_nmcli(wifi_info)

        assert wifi_info.connected is True
        assert wifi_info.ssid == "Home:Net"
        assert wifi_info.signal_percent == 78
        assert wifi_info.source == "nmcli"
        assert len(wifi_info.nearby) == 2
        assert wifi_info.nearby[1].security == "Open"

    def test_network_catalog_loads_all_providers_and_ipv6(self):
        from server.services.network.utils import (
            DEFAULT_PING_TARGET,
            DEFAULT_PING_TARGETS,
            KNOWN_DNS_PROVIDERS,
            _load_network_catalog,
            get_known_dns_provider,
        )

        ping_targets, default_target, providers = _load_network_catalog()
        assert ping_targets == DEFAULT_PING_TARGETS
        assert default_target == DEFAULT_PING_TARGET
        assert providers == KNOWN_DNS_PROVIDERS
        assert default_target in ping_targets
        assert len(providers) == 5

        for addresses, provider_name in providers:
            assert addresses
            for address in addresses:
                assert get_known_dns_provider(address) == provider_name
