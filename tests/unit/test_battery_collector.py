"""Unit tests for BatteryCollector sysfs and upower parsing."""
from unittest.mock import patch

from server.services.collectors.battery import BatteryCollector


class TestBatteryCollectorSysfs:
    """Tests for sysfs battery collection and aggregation."""

    def test_collect_sysfs_reads_energy_and_health_metrics(self, tmp_path):
        bat_dir = tmp_path / "BAT0"
        bat_dir.mkdir()
        (bat_dir / "capacity").write_text("82")
        (bat_dir / "status").write_text("Charging")
        (bat_dir / "online").write_text("1")
        (bat_dir / "temp").write_text("31500")  # millicelsius -> 31.5 C
        (bat_dir / "voltage_now").write_text("11400000")  # 11.4 V
        (bat_dir / "power_now").write_text("15000000")  # 15.0 W
        (bat_dir / "energy_full_design").write_text("50000000")
        (bat_dir / "energy_full").write_text("45000000")
        (bat_dir / "energy_now").write_text("36000000")
        (bat_dir / "serial_number").write_text("SN-100")
        (bat_dir / "manufacturer").write_text("ACME")
        (bat_dir / "model_name").write_text("BAT-X1")
        (bat_dir / "uevent").write_text("POWER_SUPPLY_NAME=BAT0\nPOWER_SUPPLY_ICON=battery-good\n")

        def read_file(path: str):
            name = path.rsplit("/", 1)[-1]
            p = bat_dir / name
            return p.read_text().strip() if p.exists() else None

        def read_int(path: str, default: int = 0) -> int:
            val = read_file(path)
            return int(val) if val is not None else default

        collector = BatteryCollector()
        with (
            patch.object(BatteryCollector, "_discover_batteries", return_value=["BAT0"]),
            patch("server.services.collectors.battery._read_file", side_effect=read_file),
            patch("server.services.collectors.battery._read_int", side_effect=read_int),
        ):
            info = collector._collect_sysfs()

        assert info["percentage"] == 82
        assert info["battery_level"] == "82%"
        assert info["state"] == "charging"
        assert info["charging"] is True
        assert info["discharging"] is False
        assert info["online"] is True
        assert info["temperature"] == 31.5
        assert info["voltage"] == 11.4
        assert info["energy_rate"] == 15.0
        assert info["energy_full"] == 45.0
        assert info["energy"] == 36.0
        assert info["capacity"] == 90.0
        assert info["battery_capacity_str"] == "90.0%"
        assert info["serial"] == "SN-100"
        assert info["vendor"] == "ACME"
        assert info["model"] == "BAT-X1"
        assert info["icon_name"] == "battery-good"

    def test_collect_sysfs_charge_fallback_when_energy_missing(self):
        files = {
            "/sys/class/power_supply/BAT0/capacity": "50",
            "/sys/class/power_supply/BAT0/status": "Discharging",
            "/sys/class/power_supply/BAT0/temp": "295",  # deci-celsius -> 29.5 C
            "/sys/class/power_supply/BAT0/voltage_now": "10000000",  # 10 V
            "/sys/class/power_supply/BAT0/current_now": "-2000000",  # 2 A -> 20 W
            "/sys/class/power_supply/BAT0/charge_full_design": "5000000",  # 5 Ah
            "/sys/class/power_supply/BAT0/charge_full": "4000000",  # 4 Ah -> 40 Wh
            "/sys/class/power_supply/BAT0/charge_now": "2000000",  # 2 Ah -> 20 Wh
        }

        def read_file(path: str):
            return files.get(path)

        def read_int(path: str, default: int = 0) -> int:
            val = files.get(path)
            return int(val) if val is not None else default

        collector = BatteryCollector()
        with (
            patch.object(BatteryCollector, "_discover_batteries", return_value=["BAT0"]),
            patch("server.services.collectors.battery._read_file", side_effect=read_file),
            patch("server.services.collectors.battery._read_int", side_effect=read_int),
        ):
            info = collector._collect_sysfs()

        assert info["state"] == "discharging"
        assert info["discharging"] is True
        assert info["temperature"] == 29.5
        assert info["energy_rate"] == 20.0
        assert info["energy_full"] == 40.0
        assert info["energy"] == 20.0
        assert info["capacity"] == 80.0


class TestBatteryCollectorUpower:
    """Tests for upower CLI parsing in BatteryCollector."""

    def test_collect_upower_parses_all_supported_fields(self):
        upower_out = (
            "  vendor:               LG\n"
            "  model:                BL-T41\n"
            "  serial:               9988\n"
            "  has history:          yes\n"
            "  state:                discharging\n"
            "  energy:               12.5 Wh\n"
            "  energy-full:          15.0 Wh\n"
            "  energy-rate:          4.2 W\n"
            "  voltage:              3.85 V\n"
            "  time to empty:        3.0 hours\n"
            "  time to full:         1.5 hours\n"
            "  percentage:           83%\n"
            "  temperature:          32.4 degrees C\n"
            "  capacity:             94.6%\n"
            "  icon-name:            battery-good-symbolic\n"
        ).encode("utf-8")

        collector = BatteryCollector()
        collector._upower_available = True
        collector._upower_checked = True
        collector._upower_device = "/org/freedesktop/UPower/devices/battery_BAT0"
        collector._upower_device_checked = True

        with patch("subprocess.check_output", return_value=upower_out):
            parsed = collector._collect_upower()

        assert parsed == {
            "vendor": "LG",
            "model": "BL-T41",
            "serial": "9988",
            "has_history": True,
            "state": "discharging",
            "energy": 12.5,
            "energy_full": 15.0,
            "energy_rate": 4.2,
            "voltage": 3.85,
            "time_to_empty": "3.0 hours",
            "time_to_full": "1.5 hours",
            "percentage": 83,
            "temperature": 32.4,
            "capacity": 94.6,
            "icon_name": "battery-good-symbolic",
        }
