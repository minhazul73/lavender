"""Unit tests for device model and OS detection probes."""
from unittest.mock import patch

from server.core.executor import CommandResult
from server.services.device_info import (
    _probe_deviceinfo,
    _probe_devicetree,
    _probe_dmi,
    _probe_hostnamectl,
    _probe_machine_info,
    get_device_model,
    get_os_info,
)


class TestDeviceModelProbes:
    """Tests for individual hardware model probes and fallback ordering."""

    def test_probe_devicetree_strips_null_bytes(self, tmp_path):
        dt_file = tmp_path / "model"
        dt_file.write_bytes(b"Xiaomi Redmi Note 7\x00\n")

        with (
            patch("server.services.device_info._DEVICETREE_PATHS", (str(dt_file),)),
        ):
            assert _probe_devicetree() == "Xiaomi Redmi Note 7"

    def test_probe_deviceinfo_reads_unquoted_name(self, tmp_path):
        di_file = tmp_path / "deviceinfo"
        di_file.write_text('deviceinfo_codename="xiaomi-lavender"\ndeviceinfo_name="Redmi Note 7"\n')
        real_open = open

        with (
            patch("server.services.device_info.os.path.exists", side_effect=lambda p: p == "/etc/deviceinfo"),
            patch("builtins.open", side_effect=lambda p, *a, **kw: real_open(di_file, *a, **kw)),
        ):
            assert _probe_deviceinfo() == "Redmi Note 7"

    def test_probe_dmi_filters_placeholders_and_cleans_suffix(self, tmp_path):
        placeholder = tmp_path / "product_name"
        placeholder.write_text("To Be Filled By O.E.M.\n")
        board = tmp_path / "board_name"
        board.write_text("ThinkPad X1_X1\n")

        with patch("server.services.device_info._DMI_PATHS", (str(placeholder), str(board))):
            assert _probe_dmi() == "ThinkPad X1"

    def test_probe_hostnamectl_uses_executor(self, mock_executor):
        mock_executor.register(
            ["hostnamectl"],
            CommandResult(
                returncode=0,
                stdout=" Static hostname: lavender\n  Hardware Model: Orange Pi 5\n",
                stderr="",
            ),
        )
        assert _probe_hostnamectl() == "Orange Pi 5"

    def test_probe_machine_info_reads_pretty_hostname(self, tmp_path):
        mi_file = tmp_path / "machine-info"
        mi_file.write_text('PRETTY_HOSTNAME="Lab Server"\n')
        real_open = open

        with (
            patch("server.services.device_info.os.path.exists", side_effect=lambda p: p == "/etc/machine-info"),
            patch("builtins.open", side_effect=lambda p, *a, **kw: real_open(mi_file, *a, **kw)),
        ):
            assert _probe_machine_info() == "Lab Server"

    def test_get_device_model_returns_first_matching_probe_or_fallback(self):
        with patch(
            "server.services.device_info._MODEL_PROBES",
            (lambda: None, lambda: "Second Probe", lambda: "Third Probe"),
        ):
            assert get_device_model() == "Second Probe"

        with (
            patch("server.services.device_info._MODEL_PROBES", (lambda: None,)),
            patch("server.services.device_info.platform.node", return_value=""),
        ):
            assert get_device_model() == "Linux Device"

    def test_get_os_info_parses_os_release(self, tmp_path):
        os_rel = tmp_path / "os-release"
        os_rel.write_text('NAME="Debian GNU/Linux"\nPRETTY_NAME="Debian 12"\nVERSION_ID="12"\nID=debian\n')

        with patch("server.services.device_info._OS_RELEASE_PATHS", (str(os_rel),)):
            info = get_os_info()

        assert info == {
            "name": "Debian GNU/Linux",
            "pretty_name": "Debian 12",
            "version": "12",
            "id": "debian",
        }
