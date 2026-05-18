"""Log capture for runtime processes."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ProcessLogCapture:
    """Captures stdout/stderr from a subprocess to files and in-memory buffer."""

    def __init__(self, log_dir: Path, max_lines: int = 500):
        self.log_dir = log_dir
        self.max_lines = max_lines
        self._stdout_lines: list[str] = []
        self._stderr_lines: list[str] = []
        self._stdout_file: Optional[Path] = None
        self._stderr_file: Optional[Path] = None

    def setup_files(self, issue_number: int, attempt: int):
        """Create log files for this attempt."""
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._stdout_file = self.log_dir / f"issue-{issue_number}-attempt-{attempt}-stdout.log"
        self._stderr_file = self.log_dir / f"issue-{issue_number}-attempt-{attempt}-stderr.log"

    async def read_pipe(self, pipe, tag: str):
        """Read from a pipe and capture output."""
        while True:
            line = await pipe.readline()
            if not line:
                break
            text = line.decode(errors="replace")
            if tag == "stdout":
                self._stdout_lines.append(text)
                if len(self._stdout_lines) > self.max_lines:
                    self._stdout_lines = self._stdout_lines[-self.max_lines:]
            else:
                self._stderr_lines.append(text)
                if len(self._stderr_lines) > self.max_lines:
                    self._stderr_lines = self._stderr_lines[-self.max_lines:]
            # Write to file
            filepath = self._stdout_file if tag == "stdout" else self._stderr_file
            if filepath:
                with open(filepath, "a", encoding="utf-8") as f:
                    f.write(text)

    def tail(self, n: int = 100) -> list[str]:
        """Return last n lines of combined output."""
        return (self._stdout_lines + self._stderr_lines)[-n:]
