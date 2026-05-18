"""Activity monitoring for dispatched runtime processes."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Optional


CONTINUE_PROMPT = "继续"


async def check_process_alive(proc: asyncio.subprocess.Process) -> bool:
    """Check if a process is still running."""
    return proc.returncode is None


async def check_worktree_activity(
    worktree_path: Path,
    last_check: float,
) -> bool:
    """Check if worktree has changed since last check.

    Returns True if activity detected.
    """
    try:
        for p in worktree_path.rglob("*"):
            if p.is_file() and p.stat().st_mtime > last_check:
                return True
    except (FileNotFoundError, PermissionError):
        pass
    return False


async def send_continue(proc: asyncio.subprocess.Process):
    """Send continue prompt to process stdin."""
    if proc and proc.stdin:
        try:
            await proc.stdin.write(f"{CONTINUE_PROMPT}\n".encode())
            await proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass


async def monitor_activity(
    proc: asyncio.subprocess.Process,
    worktree_path: Path,
    timeout_seconds: float,
) -> bool:
    """Monitor for activity within timeout.

    Returns True if activity detected, False if timed out.
    """
    last_activity = time.time()
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        # Check process output
        # (handled by log capture piping)

        # Check worktree changes
        if await check_worktree_activity(worktree_path, last_check=last_activity):
            last_activity = time.time()
            continue

        # Check if process still running
        if not await check_process_alive(proc):
            return False

        await asyncio.sleep(5)

    return time.time() - last_activity < timeout_seconds
