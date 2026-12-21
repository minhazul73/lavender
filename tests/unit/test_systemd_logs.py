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

