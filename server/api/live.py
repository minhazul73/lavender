"""
SSE endpoint for live monitoring data.
GET /api/device/live → SSE stream of per-metric updates.
Clients subscribe to specific metrics via query params:
  ?metrics=cpu,ram,thermal,battery,network
"""

import asyncio
import json
import logging
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from server.auth.deps import get_current_session
from server.auth.session import UserSession
from server.core.config import (
    SSE_BATTERY_INTERVAL_MS,
    SSE_CPU_INTERVAL_MS,
    SSE_KEEPALIVE_MS,
    SSE_NETWORK_INTERVAL_MS,
    SSE_RAM_INTERVAL_MS,
    SSE_THERMAL_INTERVAL_MS,
)
from server.services.live import LiveCapacityError, get_live_monitor

logger = logging.getLogger(__name__)

router = APIRouter()

ALLOWED_METRICS = ("cpu", "ram", "thermal", "battery", "network")

METRIC_INTERVALS = {
    "cpu": SSE_CPU_INTERVAL_MS / 1000.0,
    "ram": SSE_RAM_INTERVAL_MS / 1000.0,
    "thermal": SSE_THERMAL_INTERVAL_MS / 1000.0,
    "battery": SSE_BATTERY_INTERVAL_MS / 1000.0,
    "network": SSE_NETWORK_INTERVAL_MS / 1000.0,
}


async def sse_generator(metrics: list[str] | None, reserve_client: bool = True):
    """Generate SSE events pulling from the live monitor buffers.

    Each metric is streamed on its own individually configured interval
    (CPU: 1s, Network: 2s, RAM: 3s, Battery: 3s, Thermal: 5s).
    On client connection, an initial sample of all requested metrics is yielded
    immediately so the client displays live data without initial delay.

    A comment frame (`: keepalive\n\n`) is sent every 15 seconds to prevent
    browsers and mobile HTTP clients from terminating the keepalive-less connection.
    """
    monitor = get_live_monitor()
    if metrics:
        requested = [m for m in ALLOWED_METRICS if m in set(metrics)]
    else:
        requested = list(ALLOWED_METRICS)

    getters = {
        "cpu": monitor.get_cpu,
        "ram": monitor.get_ram,
        "thermal": monitor.get_thermal,
        "battery": monitor.get_battery,
        "network": monitor.get_network,
    }

    async def _emit_metric(metric: str) -> str:
        """Fetch and format latest reading for a metric into an SSE event string."""
        try:
            data = await getters[metric]()
        except Exception:
            # One bad sensor read must not kill the whole stream, but
            # it should still be visible in the logs and to the client.
            logger.exception("SSE collector failed for metric %r", metric)
            payload = json.dumps(
                {"metric": metric, "error": "collect_failed"},
                separators=(",", ":"),
            )
        else:
            payload = json.dumps(
                {"metric": metric, "data": data}, separators=(",", ":")
            )
        return f"data: {payload}\n\n"

    # Keepalive deadlines are independent of metric scheduling and collection.
    keepalive_interval = SSE_KEEPALIVE_MS / 1000.0
    next_keepalive = None

    async def _emit_metric_events(metric: str):
        """Emit a metric frame, interleaving keepalives if collection is slow."""
        nonlocal next_keepalive

        collection = asyncio.create_task(_emit_metric(metric))
        try:
            while not collection.done():
                timeout = max(0.0, next_keepalive - time.monotonic())
                done, _ = await asyncio.wait({collection}, timeout=timeout)
                if collection in done:
                    break

                logger.debug("Sending SSE keepalive heartbeat")
                yield ": keepalive\n\n"
                next_keepalive = time.monotonic() + keepalive_interval

            yield await collection
        finally:
            if not collection.done():
                collection.cancel()
                await asyncio.gather(collection, return_exceptions=True)

    # Start background collectors on first SSE client if not already reserved
    if reserve_client:
        await monitor.add_client()
    try:
        next_keepalive = time.monotonic() + keepalive_interval

        # Initial burst: emit current state immediately, without starving heartbeats.
        for metric in requested:
            async for event in _emit_metric_events(metric):
                yield event

        now = time.monotonic()
        next_send = {
            metric: now + METRIC_INTERVALS.get(metric, 1.0)
            for metric in requested
        }

        while True:
            now = time.monotonic()

            # Send an idle keepalive before the next metric deadline.
            if now >= next_keepalive:
                logger.debug("Sending SSE keepalive heartbeat")
                yield ": keepalive\n\n"
                next_keepalive = time.monotonic() + keepalive_interval

            due = [m for m in requested if now >= next_send[m]]
            for metric in due:
                async for event in _emit_metric_events(metric):
                    yield event
                interval = METRIC_INTERVALS.get(metric, 1.0)
                now = time.monotonic()
                next_send[metric] = max(now + interval, next_send[metric] + interval)

            next_due_time = min(
                min(next_send[m] for m in requested),
                next_keepalive,
            )
            sleep_sec = max(0.05, next_due_time - time.monotonic())
            await asyncio.sleep(sleep_sec)
    finally:
        if reserve_client:
            await monitor.remove_client()


class SSEStreamingResponse(StreamingResponse):
    """StreamingResponse that releases reserved monitor capacity on disconnect or completion."""

    def __init__(self, *args, monitor, **kwargs):
        """Initialize streaming response with live monitor instance for capacity tracking."""
        super().__init__(*args, **kwargs)
        self._monitor = monitor
        self._released = False

    async def __call__(self, scope, receive, send) -> None:
        """Execute streaming response and release monitor capacity reservation on completion."""
        try:
            await super().__call__(scope, receive, send)
        finally:
            if not self._released:
                self._released = True
                try:
                    await asyncio.shield(self._monitor.remove_client())
                except Exception:
                    logger.exception("Failed to release SSE client capacity")


@router.get(
    "/device/live",
    include_in_schema=False,
    responses={503: {"description": "Maximum live SSE clients reached"}},
)
@router.get(
    "/live",
    summary="Stream live telemetry via SSE",
    responses={503: {"description": "Maximum live SSE clients reached"}},
)
async def live_sse(
    metrics: Annotated[list[str] | None, Query(description="Comma-separated metric names")] = None,
    session: Annotated[UserSession | None, Depends(get_current_session)] = None,
):
    """SSE endpoint streaming live metrics. Publicly accessible for overview homepage.

    Open with:  EventSource('/api/device/live?metrics=cpu,ram,thermal,battery,network')
    """
    monitor = get_live_monitor()
    try:
        await monitor.add_client()
    except LiveCapacityError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        if metrics is not None:
            flat_metrics = [m.strip() for metric in metrics for m in str(metric).split(",")]
        else:
            flat_metrics = None

        return SSEStreamingResponse(
            sse_generator(flat_metrics, reserve_client=False),
            monitor=monitor,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    except Exception:
        await monitor.remove_client()
        raise
