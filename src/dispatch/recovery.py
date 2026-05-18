"""Restart recovery: handling dispatcher restart with in-memory state."""
from __future__ import annotations

from typing import Any, Dict, List

from src.gitea.client import GiteaClient
from src.labels.validator import extract_agent_labels


async def scan_stale_assigned(
    gitea: GiteaClient,
    observation_timeout_seconds: int = 300,
) -> List[int]:
    """Find issues in agent:assigned state that may need redispatch after restart.

    On restart, issues with agent:assigned enter an observation period.
    If still agent:assigned after observation, they are candidates for redispatch.
    """
    issues = await gitea.list_issues(state="open")
    stale = []
    for issue in issues:
        labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
        agent_labels = extract_agent_labels(labels)
        if agent_labels == ["agent:assigned"]:
            stale.append(issue["number"])
    return stale


async def recover_running_state(
    gitea: GiteaClient,
) -> Dict[int, str]:
    """Recover state from Gitea labels after restart.

    Returns mapping of issue_number -> current agent state.
    """
    issues = await gitea.list_issues(state="open")
    state_map: Dict[int, str] = {}
    for issue in issues:
        labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
        agent_labels = extract_agent_labels(labels)
        if agent_labels:
            state_map[issue["number"]] = agent_labels[0]
    return state_map
