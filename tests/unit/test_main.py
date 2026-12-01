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
            pass


@pytest.mark.asyncio
async def test_lifespan_reraises_when_outer_task_is_cancelled():
    ready = asyncio.Event()
    blocker = asyncio.Future()

    async def slow_cleanup():
        ready.set()
        try:
            await blocker
        except asyncio.CancelledError:
            # Delay slightly before finishing cancellation so outer cancel arrives while awaiting
            await asyncio.sleep(0.05)
            raise

    with (
        patch("server.main.DEBUG", False),
        patch("server.main._periodic_session_cleanup", side_effect=slow_cleanup),
    ):
        async def run_lifespan():
            async with lifespan(app):
                await ready.wait()

        outer_task = asyncio.create_task(run_lifespan())
        await ready.wait()
        await asyncio.sleep(0)
        outer_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await outer_task
        assert outer_task.cancelled()

    if not blocker.done():
        blocker.cancel()
