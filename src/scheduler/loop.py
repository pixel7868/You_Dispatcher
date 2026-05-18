"""Scheduler loop: polling, dispatch, and supervision."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional, Set

from src.config import Config
from src.dispatch.orchestrator import DispatchOrchestrator
from src.gitea.client import GiteaClient
from src.runtime.activity import check_process_alive, send_continue
from src.runtime.classifier import ErrorType, classify_error, suggested_suspend_hours
from src.runtime.registry import RuntimeAttempt

logger = logging.getLogger(__name__)


class Scheduler:
    """Main scheduler loop."""

    def __init__(self, config: Config):
        self.config = config
        self.gitea = GiteaClient(config)
        self.dispatch = DispatchOrchestrator(config, self.gitea)
        self.dispatch.init_runtimes()

        # Process tracking: issue_number -> (proc, attempt)
        self._processes: Dict[int, tuple[asyncio.subprocess.Process, RuntimeAttempt]] = {}
        self._label_cache: Dict[int, str] = {}

    async def run(self):
        """Run the scheduler loop."""
        mode = self.config.scheduler_mode
        if mode == "run-once":
            await self._dispatch_cycle()
            return

        # Daemon mode
        backoff = self.config.scheduler_api_error_backoff_seconds
        while True:
            try:
                await self._tick()
                await asyncio.sleep(self.config.scheduler_poll_interval_seconds)
            except Exception:
                logger.exception("Scheduler error")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self.config.scheduler_max_api_error_backoff_seconds)

    async def run_once(self):
        """Run a single dispatch cycle (for run-once mode or manual trigger)."""
        await self._dispatch_cycle()

    async def _dispatch_cycle(self):
        """Execute one dispatch cycle."""
        dispatched = await self.dispatch.poll_and_dispatch()
        if dispatched:
            logger.info(f"Dispatched issues: {dispatched}")

        # Supervise running processes
        await self._supervise()

    async def _supervise(self):
        """Check on running processes and recover if needed."""
        to_remove: List[int] = []
        for issue_num, (proc, attempt) in self._processes.items():
            if not await check_process_alive(proc):
                to_remove.append(issue_num)
                continue

            # Check activity timeout
            if attempt.inactive_seconds > 3600:
                await send_continue(proc)
                await asyncio.sleep(30)
                # Check if recovered
                if attempt.inactive_seconds > 3630:
                    to_remove.append(issue_num)
                    logger.warning(f"Redispatching issue {issue_num} due to inactivity")

        for issue_num in to_remove:
            self._processes.pop(issue_num, None)

    async def _track_process(
        self, issue_num: int, proc: asyncio.subprocess.Process, attempt: RuntimeAttempt
    ):
        """Start tracking a dispatched process."""
        self._processes[issue_num] = (proc, attempt)
        try:
            await proc.wait()
        finally:
            self._processes.pop(issue_num, None)
            attempt.touch_activity()

    def pause(self):
        self.dispatch.pause()

    def resume(self):
        self.dispatch.resume()

    @property
    def is_paused(self) -> bool:
        return self.dispatch.is_paused

    # --- Status queries ---

    def status(self) -> Dict[str, Any]:
        """Return dispatcher status for UI."""
        return {
            "paused": self.is_paused,
            "capacity_used": self.dispatch._active_capacity(),
            "capacity_max": self.config.dispatch_max_assigned_tasks,
            "runtimes": {
                rt_type: {
                    "status": rt.status.value,
                    "active": rt.active_count,
                }
                for rt_type, rt in self.dispatch.runtimes.items()
            },
        }

    def queue_info(self) -> Dict[str, Any]:
        """Return queue information for UI."""
        return {
            "attempts": len(self.dispatch.attempts),
            "tracked_processes": len(self._processes),
        }
