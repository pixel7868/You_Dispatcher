"""Candidate issue selection and sorting."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.labels.validator import (
    PRIORITY_ORDER,
    extract_agent_labels,
    extract_priority_labels,
    validate_candidate_labels,
)


def sort_key(issue: Dict[str, Any]) -> tuple[int, int]:
    """Generate sort key for candidate issues.

    Sorts by priority (P0=0 first), then issue number ASC.
    """
    labels = issue.get("labels", [])
    priorities = extract_priority_labels([lbl.get("name", "") for lbl in labels])
    prio_idx = PRIORITY_ORDER.get(priorities[0], 99) if priorities else 99
    return (prio_idx, issue.get("number", 0))


def filter_candidates(
    issues: List[Dict[str, Any]],
    dependencies: dict[int, List[int]],
    done_numbers: set[int],
) -> List[Dict[str, Any]]:
    """Filter and sort issues into dispatch candidates.

    Args:
        issues: List of issue dicts from Gitea.
        dependencies: Mapping issue_number -> list of dependency issue numbers.
        done_numbers: Set of issue numbers that are agent:done.
    """
    candidates = []
    for issue in issues:
        labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
        ok, reason = validate_candidate_labels(labels)
        if not ok:
            continue

        num = issue.get("number", 0)
        deps = dependencies.get(num, [])
        if deps and not all(dep in done_numbers for dep in deps):
            continue

        candidates.append(issue)

    candidates.sort(key=sort_key)
    return candidates


def skip_reason(
    issue: Dict[str, Any],
    dependencies: dict[int, List[int]],
    done_numbers: set[int],
) -> Optional[str]:
    """Return why an issue was skipped, or None if it's a valid candidate."""
    labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
    ok, reason = validate_candidate_labels(labels)
    if not ok:
        return reason

    num = issue.get("number", 0)
    deps = dependencies.get(num, [])
    if deps:
        undone = [d for d in deps if d not in done_numbers]
        if undone:
            return f"dependencies not done: {undone}"
    return None
