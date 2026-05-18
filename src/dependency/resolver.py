"""Dependency resolution from issue body."""
from __future__ import annotations

import re
from typing import Any, Dict, List


DEPENDED_ON_RE = re.compile(r"^Depends-On:\s*(.+)$", re.MULTILINE)


def parse_dependencies(issue: Dict[str, Any]) -> List[int]:
    """Parse Depends-On field from issue body.

    Returns list of issue numbers, empty list if no dependencies.
    """
    body = issue.get("body", "") or ""
    matches = DEPENDED_ON_RE.findall(body)
    numbers = []
    for line in matches:
        for token in line.split(","):
            token = token.strip()
            # Extract number from "#123" format
            num_match = re.search(r"#(\d+)", token)
            if num_match:
                numbers.append(int(num_match.group(1)))
    return numbers


def build_dependency_map(issues: List[Dict[str, Any]]) -> dict[int, List[int]]:
    """Build a mapping of issue_number -> dependencies for all issues."""
    return {issue["number"]: parse_dependencies(issue) for issue in issues}


def collect_done_numbers(issues: List[Dict[str, Any]]) -> set[int]:
    """Collect issue numbers that are in agent:done state."""
    done = set()
    for issue in issues:
        labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
        if "agent:done" in labels:
            done.add(issue["number"])
    return done
