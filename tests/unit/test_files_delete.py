import os
from unittest.mock import patch

import pytest

from server.services.files import delete_entries


def test_delete_entries_removes_files_and_directories(tmp_path):
    target_file = tmp_path / "sample.txt"
    target_file.write_text("hello")
    target_dir = tmp_path / "subdir"
    target_dir.mkdir()
    (target_dir / "nested.txt").write_text("nested")

    result = delete_entries([str(target_file), str(target_dir)])

    assert result == {
        "success": True,
        "deleted": [os.path.realpath(str(target_file)), os.path.realpath(str(target_dir))],
    }
    assert not target_file.exists()
    assert not target_dir.exists()


def test_delete_entries_skips_missing_and_rejects_protected(tmp_path):
    missing = tmp_path / "does_not_exist.txt"
    assert delete_entries([str(missing)]) == {"success": True, "deleted": []}

    with pytest.raises(ValueError, match="Cannot delete protected system directory"):
        delete_entries(["/etc"])


def test_delete_entries_requires_admin_when_parent_not_writable(tmp_path):
    target_file = tmp_path / "protected.txt"
    target_file.write_text("data")

    with patch("os.access", return_value=False):
        with pytest.raises(PermissionError, match="Permission denied"):
            delete_entries([str(target_file)], is_admin=False)

        with patch("server.services.files.run_sudo_command", return_value=(0, "", "")) as mock_sudo:
            result = delete_entries([str(target_file)], is_admin=True)
            assert result == {"success": True, "deleted": [os.path.realpath(str(target_file))]}
            mock_sudo.assert_called_once_with(["rm", "-rf", os.path.realpath(str(target_file))])
