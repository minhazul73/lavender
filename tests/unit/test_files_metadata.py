from datetime import datetime
from unittest.mock import patch

from server.services.files import (
    DEFAULT_DATE_FORMAT,
    OCTET_STREAM_MIME,
    get_raw_file_stream,
    list_directory,
    read_file_preview,
    save_file_content,
)


def test_file_metadata_uses_default_date_and_octet_stream_mime(tmp_path):
    target = tmp_path / "payload.unknownext"
    target.write_bytes(b"\x00\x01\x02\x03")
    expected_mtime = datetime.fromtimestamp(target.stat().st_mtime).strftime(DEFAULT_DATE_FORMAT)

    with patch("server.services.files.mimetypes.guess_type", return_value=(None, None)):
        listing = list_directory(str(tmp_path))
        entry = next(item for item in listing["items"] if item["name"] == target.name)
        assert entry["mime_type"] == OCTET_STREAM_MIME
        assert entry["modified_human"] == expected_mtime

        preview = read_file_preview(str(target))
        assert preview["mime_type"] == OCTET_STREAM_MIME
        assert preview["modified"] == expected_mtime

        stream_info = get_raw_file_stream(str(target))
        assert stream_info["media_type"] == OCTET_STREAM_MIME


def test_save_file_content_formats_modified_date(tmp_path):
    target = tmp_path / "note.txt"
    target.write_text("before", encoding="utf-8")

    result = save_file_content(str(target), "after")
    expected_mtime = datetime.fromtimestamp(target.stat().st_mtime).strftime(DEFAULT_DATE_FORMAT)

    assert result["success"] is True
    assert result["modified"] == expected_mtime
