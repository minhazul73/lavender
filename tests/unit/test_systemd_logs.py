import json
from unittest.mock import patch

from server.services.systemd import get_recent_logs


def test_get_recent_logs_parses_realtime_timestamp():
    # Mock journalctl JSON output with microseconds since epoch
    mock_entry = {
        "__REALTIME_TIMESTAMP": "1792166401792781",
        "MESSAGE": "usb 1-4: new high-speed USB device",
        "PRIORITY": "6",
        "_SYSTEMD_UNIT": "systemd-udevd.service",
    }
    raw_output = json.dumps(mock_entry)

    with patch("server.services.systemd.run_command", return_value=(0, raw_output, "")):
        logs = get_recent_logs(lines=1)
        assert len(logs) == 1
        log = logs[0]
        # Should be formatted as ISO-8601 UTC timestamp containing T and +00:00 (or Z)
        assert "T" in log["timestamp"]
        assert "+00:00" in log["timestamp"] or "Z" in log["timestamp"]
        assert log["service"] == "systemd-udevd.service"
        assert log["level"] == "info"
        assert "usb 1-4" in log["message"]


def test_get_recent_logs_fallback_syslog_timestamp():
    mock_entry = {
        "SYSLOG_TIMESTAMP": "Oct 16 22:00:01 ",
        "MESSAGE": "CRON[123]: (root) CMD (run-parts /etc/cron.hourly)",
        "PRIORITY": "4",
        "SYSLOG_IDENTIFIER": "CRON",
    }
    raw_output = json.dumps(mock_entry)

    with patch("server.services.systemd.run_command", return_value=(0, raw_output, "")):
        logs = get_recent_logs(lines=1)
        assert len(logs) == 1
        log = logs[0]
        assert log["timestamp"] == "Oct 16 22:00:01 "
        assert log["service"] == "CRON"
        assert log["level"] == "warning"


def test_get_recent_logs_command_failure():
    with patch("server.services.systemd.run_command", return_value=(1, "", "Failed")):
        logs = get_recent_logs(lines=5)
        assert logs == []


def test_get_recent_logs_handles_none_and_byte_arrays_and_priority():
    # Test None MESSAGE, byte array MESSAGE, list of messages, and malformed PRIORITY
    entries = [
        {"MESSAGE": None, "PRIORITY": 2, "_COMM": "test1"},
        {"MESSAGE": [72, 101, 108, 108, 111], "PRIORITY": [3], "_SYSTEMD_UNIT": "test2.service"},
        {"MESSAGE": ["Hello", "World"], "PRIORITY": "invalid", "_COMM": "test3"},
        {"MESSAGE": "A" * 300, "PRIORITY": "6", "_COMM": "test4"},
    ]
    raw_output = "\n".join(json.dumps(e) for e in entries)

    with patch("server.services.systemd.run_command", return_value=(0, raw_output, "")):
        logs = get_recent_logs(lines=4)
        assert len(logs) == 4
        # 1. None message -> ""
        assert logs[0]["message"] == ""
        assert logs[0]["level"] == "error"
        # 2. Byte array message decoded -> Hello
        assert logs[1]["message"] == "Hello"
        assert logs[1]["level"] == "warning"
        # 3. List of messages joined, invalid priority defaults to info
        assert logs[2]["message"] == "Hello World"
        assert logs[2]["level"] == "info"
        # 4. Long message truncated with ellipsis
        assert logs[2]["message"] != ""
        assert logs[3]["message"].endswith("…")
        assert len(logs[3]["message"]) == 201


def test_list_services_uses_service_flag_and_sudo_fallback():
    from server.services.systemd import (
        SYSTEMCTL_BIN,
        SYSTEMD_SERVICE_FLAG,
        SYSTEMD_USER_FLAG,
        get_all_units,
        list_services,
    )

    user_out = "demo.service loaded active running Demo User Service\n"
    sys_out = "ssh.service loaded active running OpenBSD Secure Shell server\n"

    with (
        patch(
            "server.services.systemd.run_command",
            side_effect=[(0, user_out, ""), (1, "", "denied")],
        ) as mock_run,
        patch(
            "server.services.systemd.run_sudo_command",
            return_value=(0, sys_out, ""),
        ) as mock_sudo,
    ):
        services = list_services()

    assert len(services) == 2
    assert services[0]["scope"] == "user"
    assert services[1]["scope"] == "system"
    user_cmd = mock_run.call_args_list[0].args[0]
    sys_cmd = mock_run.call_args_list[1].args[0]
    assert user_cmd[:3] == [SYSTEMCTL_BIN, SYSTEMD_USER_FLAG, "list-units"]
    assert SYSTEMD_SERVICE_FLAG in user_cmd
    assert sys_cmd[:2] == [SYSTEMCTL_BIN, "list-units"]
    assert SYSTEMD_SERVICE_FLAG in sys_cmd
    mock_sudo.assert_called_once_with(sys_cmd, timeout=15)

    with (
        patch("server.services.systemd.run_command", return_value=(0, user_out, "")) as mock_run_units,
        patch("server.services.systemd.run_sudo_command", return_value=(0, sys_out, "")) as mock_sudo_units,
    ):
        units = get_all_units()

    assert len(units) == 2
    assert SYSTEMD_SERVICE_FLAG not in mock_run_units.call_args.args[0]
    assert SYSTEMD_SERVICE_FLAG not in mock_sudo_units.call_args.args[0]

