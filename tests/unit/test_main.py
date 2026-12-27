import asyncio
from unittest.mock import patch

import pytest

from server.main import _periodic_session_cleanup, app, lifespan, run


def test_run_default():
    with patch("server.core.config.HOST", "127.0.0.1"), patch("server.core.config.PORT", 8080), patch("uvicorn.run") as mock_run:
        run()
        mock_run.assert_called_once_with(
            "server.main:app",
            host="127.0.0.1",
            port=8080,
            reload=False,
        )


def test_run_custom_arguments():
    with patch("uvicorn.run") as mock_run:
        run(host="0.0.0.0", port=9090)
        mock_run.assert_called_once_with(
            "server.main:app",
            host="0.0.0.0",
            port=9090,
            reload=False,
        )


def test_run_explicit_zero_port():
    with (
        patch("server.core.config.HOST", "127.0.0.1"),
        patch("server.core.config.PORT", 8080),
        patch("uvicorn.run") as mock_run,
    ):
        run(port=0)
        mock_run.assert_called_once_with(
            "server.main:app",
            host="127.0.0.1",
            port=0,
            reload=False,
        )


@pytest.mark.asyncio
async def test_periodic_session_cleanup_reraises_cancelled_error():
    task = asyncio.create_task(_periodic_session_cleanup())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()


@pytest.mark.asyncio
async def test_lifespan_cancels_cleanup_task_cleanly():
    with patch("server.main.DEBUG", False):
        async with lifespan(app):
            await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_lifespan_reraises_when_outer_task_is_cancelled():
    cancelling_cleanup = asyncio.Event()
    cleanup_blocker = asyncio.Future()

    async def slow_cleanup():
        try:
            await asyncio.Future()
        except asyncio.CancelledError:
            cancelling_cleanup.set()
            await cleanup_blocker
            raise

    with (
        patch("server.main.DEBUG", False),
        patch("server.main._periodic_session_cleanup", side_effect=slow_cleanup),
    ):
        async def run_lifespan():
            async with lifespan(app):
                await asyncio.sleep(0)

        outer_task = asyncio.create_task(run_lifespan())
        await cancelling_cleanup.wait()
        outer_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await outer_task
        assert outer_task.cancelled()

    if not cleanup_blocker.done():
        cleanup_blocker.cancel()


def test_device_prefix_and_headers_constants():
    from server.main import CACHE_CONTROL_HEADER, DEVICE_API_PREFIX, LEGACY_TAG, NO_CACHE_VALUE

    assert DEVICE_API_PREFIX == "/api/device"
    assert LEGACY_TAG == "Legacy"
    assert CACHE_CONTROL_HEADER == "Cache-Control"
    assert NO_CACHE_VALUE == "no-cache, no-store, must-revalidate"

    openapi_paths = set(app.openapi()["paths"].keys())
    assert f"{DEVICE_API_PREFIX}/info" in openapi_paths
    assert f"{DEVICE_API_PREFIX}/battery" in openapi_paths
    assert f"{DEVICE_API_PREFIX}/network" not in openapi_paths
