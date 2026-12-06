import pytest

from server.core.sysfs import SystemSysfsReader, set_sysfs_reader
from server.services.collectors.ram import RAMCollector
from server.services.processes import get_memory_human
from server.utils.memory import compute_memory_metrics, format_mem_kb, parse_meminfo_text
from tests.mocks.sysfs import MockSysfsReader

SAMPLE_MEMINFO = (
    "MemTotal:        3670016 kB\n"
    "MemFree:          503091 kB\n"
    "MemAvailable:    1630016 kB\n"
    "Buffers:          120000 kB\n"
    "Cached:          1000000 kB\n"
    "Shmem:             98304 kB\n"
    "SwapTotal:       5557452 kB\n"
    "SwapFree:        5557452 kB\n"
    "InvalidLineWithoutColon\n"
    "EmptyValue:\n"
    "NonIntValue:     abc kB\n"
)


def test_parse_meminfo_text_handles_valid_and_malformed_lines():
    assert parse_meminfo_text(None) == {}
    parsed = parse_meminfo_text(SAMPLE_MEMINFO)
    assert parsed["MemTotal"] == 3670016
    assert parsed["MemAvailable"] == 1630016
    assert parsed["SwapTotal"] == 5557452
    assert "InvalidLineWithoutColon" not in parsed
    assert "EmptyValue" not in parsed
    assert "NonIntValue" not in parsed


def test_compute_memory_metrics_defaults_and_clamping():
    metrics = compute_memory_metrics({"MemTotal": 1000, "MemFree": 1200})
    assert metrics["available"] == 1200
    assert metrics["used"] == 0
    assert metrics["used_pct"] == 0.0
    assert metrics["swap_used"] == 0

    zero_metrics = compute_memory_metrics({})
    assert zero_metrics["total"] == 0
    assert zero_metrics["used_pct"] == 0.0


def test_format_mem_kb():
    assert format_mem_kb(-5) == "0 kB"
    assert format_mem_kb(0) == "0 kB"
    assert format_mem_kb(512) == "512 kB"
    assert format_mem_kb(2048) == "2.0 MB"
    assert format_mem_kb(3670016) == "3.5 GB"


@pytest.mark.asyncio
async def test_ram_collector_and_get_memory_human_match_on_same_meminfo():
    reader = MockSysfsReader({"/proc/meminfo": SAMPLE_MEMINFO})
    set_sysfs_reader(reader)
    try:
        collector = RAMCollector()
        sse_data = await collector.collect()
        rest_data = get_memory_human()
    finally:
        set_sysfs_reader(SystemSysfsReader())

    parsed = rest_data["parsed"]
    assert rest_data["error"] == ""
    assert parsed["total"] == format_mem_kb(sse_data["total"])
    assert parsed["used"] == format_mem_kb(sse_data["used"])
    assert parsed["available"] == format_mem_kb(sse_data["available"])
    assert parsed["free"] == format_mem_kb(sse_data["free"])
    assert parsed["swap_total"] == format_mem_kb(sse_data["swap_total"])
    assert parsed["swap_used"] == format_mem_kb(sse_data["swap_used"])
    assert parsed["swap_free"] == format_mem_kb(sse_data["swap_free"])
    assert parsed["percent"] == round(sse_data["used_pct"], 1)


def test_get_memory_human_handles_missing_and_empty_meminfo():
    set_sysfs_reader(MockSysfsReader({}))
    try:
        missing = get_memory_human()
        assert missing["parsed"] == {}
        assert missing["error"] == "Cannot read /proc/meminfo"

        set_sysfs_reader(MockSysfsReader({"/proc/meminfo": "MemTotal: 0 kB\n"}))
        empty = get_memory_human()
        assert empty["parsed"] == {}
        assert empty["error"] == "No memory data available"
    finally:
        set_sysfs_reader(SystemSysfsReader())
