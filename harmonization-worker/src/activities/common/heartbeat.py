"""
Generic heartbeat utility for Temporal activities.

Provides a context manager to run periodic heartbeats while executing
long-running activity work.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Awaitable, Callable, TypeVar

from temporalio import activity

from activities.common.activitiy_config import HeartbeatConfig

logger = logging.getLogger(__name__)

T = TypeVar("T")


@asynccontextmanager
async def heartbeat_context(
    heartbeat_config: HeartbeatConfig,
) -> AsyncIterator[None]:
    """
    Async context manager that sends heartbeats to Temporal at configured intervals.

    Args:
        heartbeat_config: Heartbeat configuration.

    Usage:
        async with heartbeat_context(config.heartbeat):
            result = await loop.run_in_executor(None, blocking_work)
    """
    if not heartbeat_config.enabled:
        yield
        return

    stop_event = asyncio.Event()

    async def heartbeat_loop() -> None:
        while not stop_event.is_set():
            try:
                activity.heartbeat()
            except Exception:
                logger.warning("Error sending heartbeat", exc_info=True)
            try:
                await asyncio.wait_for(
                    stop_event.wait(), timeout=heartbeat_config.interval_seconds
                )
            except asyncio.TimeoutError:
                logger.error("Heartbeat timeout", exc_info=True)

    heartbeat_task = asyncio.create_task(heartbeat_loop())
    try:
        yield
    finally:
        stop_event.set()
        heartbeat_task.cancel()
        try:
            await heartbeat_task
        except asyncio.CancelledError:
            logger.warning("Heartbeat task cancelled", exc_info=True)


async def run_with_heartbeat(
    work_fn: Callable[..., T],
    *args: Any,
    heartbeat_config: HeartbeatConfig,
    **kwargs: Any,
) -> T:
    """
    Run a blocking function in an executor with heartbeat support.

    Args:
        work_fn: The blocking function to execute
        *args: Positional arguments to pass to work_fn
        heartbeat_config: Heartbeat configuration
        **kwargs: Keyword arguments to pass to work_fn

    Returns:
        The result of work_fn
    """
    loop = asyncio.get_event_loop()
    async with heartbeat_context(heartbeat_config):
        return await loop.run_in_executor(None, lambda: work_fn(*args, **kwargs))


async def run_async_with_heartbeat(
    work_fn: Callable[..., Awaitable[T]],
    *args: Any,
    heartbeat_config: HeartbeatConfig,
    **kwargs: Any,
) -> T:
    """
    Run an async function with heartbeat support.

    Args:
        work_fn: The async function to execute
        *args: Positional arguments to pass to work_fn
        heartbeat_config: Heartbeat configuration
        **kwargs: Keyword arguments to pass to work_fn

    Returns:
        The result of work_fn
    """
    async with heartbeat_context(heartbeat_config):
        return await work_fn(*args, **kwargs)
