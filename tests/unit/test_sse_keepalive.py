"""Unit tests for SSE keepalive heartbeat behavior."""

import asyncio

import pytest

from server.core.config import SSE_KEEPALIVE_MS


def _fake_monitor(cpu_collector=None):
    class FakeMonitor:
        async def get_cpu(self):
            if cpu_collector is not None:
                return await cpu_collector()
            return {"usage": 12}

        async def get_ram(self):
            return {}

        async def get_thermal(self):
            return {}

        async def get_battery(self):
            return {}

        async def get_network(self):
            return {}

    return FakeMonitor()


def test_sse_keepalive_config_constant():
    """Keep the configured heartbeat interval at 15 seconds."""
    assert SSE_KEEPALIVE_MS == 15_000


@pytest.mark.asyncio
async def test_sse_generator_emits_keepalive_frame(monkeypatch):
    """A heartbeat is emitted while the stream has no metric update due."""
    import server.api.live as live

    monkeypatch.setattr(live, "get_live_monitor", _fake_monitor)
    monkeypatch.setattr(live, "SSE_KEEPALIVE_MS", 10)

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        first_event = await asyncio.wait_for(anext(generator), timeout=1)
        assert first_event.startswith("data: ")
        assert '"metric":"cpu"' in first_event

        heartbeat = await asyncio.wait_for(anext(generator), timeout=1)
        assert heartbeat == ": keepalive\n\n"
    finally:
        await generator.aclose()


@pytest.mark.asyncio
async def test_sse_generator_emits_keepalive_during_slow_collection(monkeypatch):
    """A pending metric collection must not block a due heartbeat."""
    import server.api.live as live

    release_collector = asyncio.Event()

    async def slow_cpu_collector():
        await release_collector.wait()
        return {"usage": 42}

    monkeypatch.setattr(
        live, "get_live_monitor", lambda: _fake_monitor(slow_cpu_collector)
    )
    monkeypatch.setattr(live, "SSE_KEEPALIVE_MS", 10)

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        heartbeat = await asyncio.wait_for(anext(generator), timeout=1)
        assert heartbeat == ": keepalive\n\n"

        release_collector.set()
        metric_event = await asyncio.wait_for(anext(generator), timeout=1)
        assert metric_event.startswith("data: ")
        assert '"usage":42' in metric_event
    finally:
        release_collector.set()
        await generator.aclose()



@pytest.mark.asyncio
async def test_sse_generator_reports_collector_failure(monkeypatch, caplog):
    """A failed collector produces an error event without ending the stream."""
    import logging

    import server.api.live as live

    async def failing_cpu_collector():
        raise RuntimeError("sensor unavailable")

    monkeypatch.setattr(
        live, "get_live_monitor", lambda: _fake_monitor(failing_cpu_collector)
    )

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        with caplog.at_level(logging.ERROR, logger="server.api.live"):
            event = await asyncio.wait_for(anext(generator), timeout=1)

        assert '"metric":"cpu"' in event
        assert '"error":"collect_failed"' in event
        assert "SSE collector failed for metric 'cpu'" in caplog.text
    finally:
        await generator.aclose()


@pytest.mark.asyncio
async def test_sse_generator_cancels_pending_collection_on_close(monkeypatch):
    """Closing a stream cancels an in-flight metric collection."""
    import server.api.live as live

    collector_started = asyncio.Event()
    collector_cancelled = asyncio.Event()

    async def slow_cpu_collector():
        collector_started.set()
        try:
            await asyncio.Event().wait()
        finally:
            collector_cancelled.set()

    monkeypatch.setattr(
        live, "get_live_monitor", lambda: _fake_monitor(slow_cpu_collector)
    )
    monkeypatch.setattr(live, "SSE_KEEPALIVE_MS", 10)

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        heartbeat = await asyncio.wait_for(anext(generator), timeout=1)
        assert heartbeat == ": keepalive\n\n"
        assert collector_started.is_set()
    finally:
        await generator.aclose()

    await asyncio.wait_for(collector_cancelled.wait(), timeout=1)


@pytest.mark.asyncio
async def test_sse_generator_emits_scheduled_metric_update(monkeypatch):
    """A metric is collected again when its individual polling deadline is due."""
    import server.api.live as live

    monkeypatch.setattr(live, "get_live_monitor", _fake_monitor)
    monkeypatch.setitem(live.METRIC_INTERVALS, "cpu", 0.01)
    monkeypatch.setattr(live, "SSE_KEEPALIVE_MS", 10_000)

    generator = live.sse_generator(["cpu"], reserve_client=False)
    try:
        initial_event = await asyncio.wait_for(anext(generator), timeout=1)
        scheduled_event = await asyncio.wait_for(anext(generator), timeout=1)

        assert initial_event.startswith("data: ")
        assert scheduled_event.startswith("data: ")
        assert '"metric":"cpu"' in scheduled_event
    finally:
        await generator.aclose()


@pytest.mark.asyncio
async def test_sse_generator_defaults_to_all_metrics(monkeypatch):
    """Omitting the metric filter sends one initial sample for every supported metric."""
    import json

    import server.api.live as live

    monkeypatch.setattr(live, "get_live_monitor", _fake_monitor)

    generator = live.sse_generator(None, reserve_client=False)
    try:
        events = [
            await asyncio.wait_for(anext(generator), timeout=1)
            for _ in live.ALLOWED_METRICS
        ]
    finally:
        await generator.aclose()

    emitted_metrics = {
        json.loads(event.removeprefix("data: ").strip())["metric"]
        for event in events
    }
    assert emitted_metrics == set(live.ALLOWED_METRICS)


@pytest.mark.asyncio
async def test_sse_generator_releases_reserved_client_on_close(monkeypatch):
    """The generator releases monitor capacity when a reserved stream closes."""
    import server.api.live as live

    class ReservableMonitor:
        def __init__(self):
            self.added = 0
            self.removed = 0

        async def add_client(self):
            self.added += 1

        async def remove_client(self):
            self.removed += 1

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

    monitor = ReservableMonitor()
    monkeypatch.setattr(live, "get_live_monitor", lambda: monitor)

    generator = live.sse_generator(["cpu"])
    try:
        event = await asyncio.wait_for(anext(generator), timeout=1)
        assert event.startswith("data: ")
        assert monitor.added == 1
        assert monitor.removed == 0
    finally:
        await generator.aclose()

    assert monitor.removed == 1
