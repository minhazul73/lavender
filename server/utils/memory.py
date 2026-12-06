"""
Shared /proc/meminfo parsing, calculation, and formatting helpers.
"""

from __future__ import annotations

PROC_MEMINFO_PATH = "/proc/meminfo"


def parse_meminfo_text(text: str | None) -> dict[str, int]:
    """Parse /proc/meminfo text into a dict of integer kB values."""
    result: dict[str, int] = {}
    if text is None:
        return result
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        tokens = val.strip().split()
        if not tokens:
            continue
        try:
            result[key] = int(tokens[0])
        except ValueError:
            pass
    return result


def compute_memory_metrics(meminfo: dict[str, int]) -> dict[str, int | float]:
    """Compute canonical RAM and swap metrics from parsed /proc/meminfo kB values.

    Uses ``MemTotal - MemAvailable`` for used RAM so live SSE telemetry and
    REST process/memory endpoints report identical memory consumption figures.
    """
    total_kb = meminfo.get("MemTotal", 0)
    free_kb = meminfo.get("MemFree", 0)
    avail_kb = meminfo.get("MemAvailable", free_kb)
    used_kb = max(total_kb - avail_kb, 0)
    buffers_kb = meminfo.get("Buffers", 0)
    cached_kb = meminfo.get("Cached", 0)
    shared_kb = meminfo.get("Shmem", 0)
    swap_total_kb = meminfo.get("SwapTotal", 0)
    swap_free_kb = meminfo.get("SwapFree", swap_total_kb)
    swap_used_kb = max(swap_total_kb - swap_free_kb, 0)

    used_pct = (used_kb / total_kb * 100.0) if total_kb > 0 else 0.0

    return {
        "total": total_kb,
        "free": free_kb,
        "available": avail_kb,
        "used": used_kb,
        "used_pct": used_pct,
        "buffers": buffers_kb,
        "cached": cached_kb,
        "shared": shared_kb,
        "swap_total": swap_total_kb,
        "swap_free": swap_free_kb,
        "swap_used": swap_used_kb,
    }


def format_mem_kb(kb: int | float) -> str:
    """Format a kilobyte count identically to frontend formatMemKb."""
    if kb < 0:
        kb = 0
    if kb < 1024:
        return f"{int(kb)} kB"
    if kb < 1024 * 1024:
        return f"{kb / 1024:.1f} MB"
    return f"{kb / (1024 * 1024):.1f} GB"
