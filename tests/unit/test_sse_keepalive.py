"""Unit tests for SSE keepalive heartbeat behavior."""

import asyncio

import pytest

from server.core.config import SSE_KEEPALIVE_MS


def test_sse_keepalive_config_constant():
    """Keep the configured heartbeat interval at 15 seconds."""
    assert SSE_KEEPALIVE_MS == 15_000


@pytest.mark.asyncio
async def test_sse_generator_emits_keepalive_frame(monkeypatch):
    """A heartbeat is emitted while the stream has no metric update due."""
    import server.api.live as live

    class FakeMonitor:
        async def get_cpu(self):
            return {"usage": 12}

        async def get_ram(self):
            return {}

        async def get_thermal(self):
            return {}

        async def get_battery(self):
            return {}

        async def get_network(self):
            return {}

    monkeypatch.setattr(live, "get_live_monitor", lambda: FakeMonitor())
    monkeypatch.setattr(live, "SSE_KEEPALIVE_MS", 10)

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        first_event = await asyncio.wait_for(anext(generator), timeout=1)
        assert first_event.startswith("data: ")
        assert '"metric":"cpu"' in first_event

        heartbeat = await asyncio.wait_for(anext(generator), timeout=1)
        assert heartbeat == ": keepalive\\n\\n"
    finally:
        await generator.aclose()
