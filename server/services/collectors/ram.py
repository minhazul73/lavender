"""
RAM metric collector from /proc/meminfo.
"""

from __future__ import annotations

from server.core.config import SSE_RAM_INTERVAL_MS
from server.services.live_buffer import MetricCollector
from server.utils.memory import PROC_MEMINFO_PATH, compute_memory_metrics, parse_meminfo_text


def _read_file(path: str) -> str | None:
    import server.services.live as live
    return live._read_file(path)


class RAMCollector(MetricCollector):
    """Collects RAM usage from /proc/meminfo.

    Uses a fixed 3s interval. The /proc/meminfo read is a single file
    read (no subprocess).
    """

    __slots__ = ("_interval_ms", "_buffer", "_stats", "_stop_event",
                 "_task")

    def __init__(self, interval_ms: int = SSE_RAM_INTERVAL_MS,
                 history_size: int = 20) -> None:
        super().__init__(interval_ms, history_size, "ram")

    async def collect(self) -> dict:
        """Return RAM metrics."""
        meminfo = self._parse_meminfo()
        if not meminfo:
            return {}

        metrics = compute_memory_metrics(meminfo)
        return {
            "total": metrics["total"],
            "free": metrics["free"],
            "available": metrics["available"],
            "used": metrics["used"],
            "used_pct": metrics["used_pct"],
            "buffers": metrics["buffers"],
            "cached": metrics["cached"],
            "swap_total": metrics["swap_total"],
            "swap_free": metrics["swap_free"],
            "swap_used": metrics["swap_used"],
        }

    def _parse_meminfo(self) -> dict[str, int]:
        """Parse /proc/meminfo, return dict of kB values."""
        return parse_meminfo_text(_read_file(PROC_MEMINFO_PATH))


RamCollector = RAMCollector
