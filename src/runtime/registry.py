"""Runtime registry and state tracking."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class RuntimeStatus(Enum):
    AVAILABLE = "available"
    BUSY = "busy"
    SUSPENDED = "suspended"
    UNAVAILABLE = "unavailable"


@dataclass
class RuntimeAttempt:
    """Tracks a single dispatch attempt for an issue."""
    issue_number: int
    attempt_number: int
    runtime_type: str
    branch: str
    worktree_path: str
    pid: Optional[int] = None
    created_at: float = field(default_factory=time.time)
    last_activity_at: float = field(default_factory=time.time)
    label_at_dispatch: str = ""
    status: str = "dispatched"

    def touch_activity(self):
        """Record activity on this attempt."""
        self.last_activity_at = time.time()

    @property
    def inactive_seconds(self) -> float:
        return time.time() - self.last_activity_at


@dataclass
class RuntimeState:
    """Tracks runtime availability and current assignments."""
    runtime_type: str
    config: Dict[str, Any]
    status: RuntimeStatus = RuntimeStatus.AVAILABLE
    suspended_until: float = 0.0
    assigned_issues: List[int] = field(default_factory=list)

    @property
    def is_available(self) -> bool:
        if self.status == RuntimeStatus.SUSPENDED and time.time() < self.suspended_until:
            return False
        if self.status == RuntimeStatus.SUSPENDED:
            self.status = RuntimeStatus.AVAILABLE
        return self.status == RuntimeStatus.AVAILABLE

    def suspend(self, hours: int = 5):
        self.status = RuntimeStatus.SUSPENDED
        self.suspended_until = time.time() + hours * 3600

    @property
    def active_count(self) -> int:
        """Count of issues occupying capacity (assigned + running)."""
        return len(self.assigned_issues)
