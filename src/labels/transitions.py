"""Safe label transition logic for agent:* state machine."""
from __future__ import annotations

from typing import List, Optional, Tuple


VALID_TRANSITIONS: dict[str, set[str]] = {
    "agent:unassigned": {"agent:assigned"},
    "agent:assigned": {"agent:running", "agent:done", "agent:failed"},
    "agent:running": {"agent:reviewing", "agent:done", "agent:failed"},
    "agent:reviewing": {"agent:done", "agent:failed"},
    "agent:done": set(),
    "agent:failed": {"agent:unassigned"},
}


def validate_transition(current: str, target: str) -> Tuple[bool, str]:
    """Check if a label transition is valid.

    Returns (allowed, reason).
    """
    allowed_next = VALID_TRANSITIONS.get(current, set())
    if target in allowed_next:
        return True, ""
    return False, f"cannot transition {current} -> {target}"


def prepare_new_labels(
    current_labels: List[str], target_agent_label: str
) -> Tuple[List[str], bool]:
    """Compute new label list with target agent:* label.

    Removes existing agent:* labels, adds target. Returns (new_labels, changed).
    """
    new_labels = [name for name in current_labels if not name.startswith("agent:")]
    new_labels.append(target_agent_label)
    changed = current_labels != new_labels
    return new_labels, changed
