import asyncio
from typing import Any

import structlog

from mhlabs_agents.shared.observability.base_tracer import BaseTracer, TraceEvent

logger = structlog.get_logger(__name__)


class CompositeTracer:
    """
    Composite pattern for fanning out trace events to multiple backends.
    Implements the zero-latency contract: emit() is synchronous and non-blocking.
    """

    def __init__(self, tracers: list[BaseTracer]) -> None:
        self.tracers = tracers
        self._pending_tasks: set[Any] = set()

    def emit(self, event: TraceEvent) -> None:
        """
        Synchronous, non-blocking emission. Schedules asyncio.create_task() and returns immediately.
        If tracers list is empty, short-circuits without creating a task.
        """
        if not self.tracers:
            return

        task = asyncio.create_task(self._emit_all(event))
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)

    async def _emit_all(self, event: TraceEvent) -> None:
        """
        Emit the event to all tracers concurrently.
        Catches exceptions per-tracer and logs them without raising.
        """
        results = await asyncio.gather(
            *[t.emit_async(event) for t in self.tracers],
            return_exceptions=True,
        )
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(
                    "tracer.emit.failed",
                    tracer_index=i,
                    error=str(result),
                    error_type=type(result).__name__,
                )

    async def flush(self) -> None:
        """
        The only blocking observability call. Awaits all pending tasks with a 30-second timeout.
        Logs (never raises) on timeout.
        """
        if not self._pending_tasks:
            return

        try:
            await asyncio.wait_for(
                asyncio.gather(*list(self._pending_tasks), return_exceptions=True),
                timeout=30.0,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "tracer.flush.timeout",
                pending_tasks=len(self._pending_tasks),
            )
        except Exception as e:
            logger.warning(
                "tracer.flush.error",
                error=str(e),
                error_type=type(e).__name__,
            )
