"""Agent state label validation."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple


AGENT_LABELS = {
    "agent:unassigned",
    "agent:assigned",
    "agent:running",
    "agent:reviewing",
    "agent:done",
    "agent:failed",
}

VALID_PRIORITY_LABELS = {"P0", "P1", "P2", "P3"}

PRIORITY_ORDER = {label: idx for idx, label in enumerate(["P0", "P1", "P2", "P3"])}


def extract_agent_labels(label_names: List[str]) -> List[str]:
    """Return all agent:* labels from a label list."""
    return [name for name in label_names if name.startswith("agent:")]


def extract_priority_labels(label_names: List[str]) -> List[str]:
    """Return all priority labels from a label list."""
    return [name for name in label_names if name in VALID_PRIORITY_LABELS]


def validate_agent_state(label_names: List[str]) -> Tuple[bool, Optional[str], Optional[str]]:
    """Validate that an issue has exactly one valid agent:* label.

    Returns (valid, agent_label, error_message).
    """
    agent_labels = extract_agent_labels(label_names)
    if not agent_labels:
        return False, None, "no agent:* label"
    if len(agent_labels) > 1:
        return False, None, f"multiple agent:* labels: {agent_labels}"
    agent = agent_labels[0]
    if agent not in AGENT_LABELS:
        return False, None, f"unknown agent:* label: {agent}"
    return True, agent, None


def validate_priority(label_names: List[str]) -> Tuple[bool, Optional[str], Optional[str]]:
    """Validate that an issue has exactly one valid priority label.

    Returns (valid, priority_label, error_message).
    """
    priorities = extract_priority_labels(label_names)
    if not priorities:
        return False, None, "no priority label"
    if len(priorities) > 1:
        return False, None, f"multiple priority labels: {priorities}"
    return True, priorities[0], None


def validate_candidate_labels(label_names: List[str]) -> Tuple[bool, str]:
    """Validate that an issue meets all label requirements for dispatch candidacy.

    Returns (valid, reason). reason is empty string if valid.
    """
    agent_ok, agent_label, agent_err = validate_agent_state(label_names)
    if not agent_ok:
        return False, agent_err or "invalid agent state"
    if agent_label != "agent:unassigned":
        return False, f"not agent:unassigned, is {agent_label}"

    prio_ok, prio_label, prio_err = validate_priority(label_names)
    if not prio_ok:
        return False, prio_err or "invalid priority"

    return True, ""


def capacity_labels() -> set[str]:
    """Return labels that occupy runtime capacity."""
    return {"agent:assigned", "agent:running"}
