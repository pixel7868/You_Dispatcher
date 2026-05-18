"""Dispatch orchestrator: candidate selection, label transition, runtime routing."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.config import Config
from src.candidate.selector import filter_candidates
from src.dependency.resolver import build_dependency_map, collect_done_numbers, parse_dependencies
from src.gitea.client import GiteaClient
from src.labels.validator import extract_agent_labels
from src.runtime.launcher import build_full_prompt, launch_runtime
from src.runtime.registry import RuntimeAttempt, RuntimeState, RuntimeStatus
from src.worktree.manager import branch_name, worktree_path, setup_worktree


class DispatchOrchestrator:
    """Coordinates dispatching issues to runtimes."""

    def __init__(self, config: Config, gitea: GiteaClient):
        self.config = config
        self.gitea = gitea
        self.attempts: List[RuntimeAttempt] = []
        self.runtimes: Dict[str, RuntimeState] = {}
        self._paused = False
        self._rr_index = 0

    def init_runtimes(self):
        """Initialize runtime state from config."""
        for rt_type in self.config.runtime_types:
            rt_config = self.config.runtime_config(rt_type)
            self.runtimes[rt_type] = RuntimeState(
                runtime_type=rt_type,
                config=rt_config,
            )

    def _active_capacity(self) -> int:
        """Count total active assignments across all runtimes."""
        total = 0
        for rt in self.runtimes.values():
            total += rt.active_count
        return total

    def _has_capacity(self) -> bool:
        return self._active_capacity() < self.config.dispatch_max_assigned_tasks

    def _select_runtime(self) -> Optional[RuntimeState]:
        """Select a runtime for dispatch based on config strategy."""
        if self.config.dispatch_single_agent:
            rt_type = self.config.dispatch_single_agent_type
            rt = self.runtimes.get(rt_type)
            if rt and rt.is_available:
                return rt
            return None

        # Round-robin through available runtimes
        runtimes = list(self.runtimes.values())
        if not runtimes:
            return None

        for _ in range(len(runtimes)):
            rt = runtimes[self._rr_index % len(runtimes)]
            self._rr_index = (self._rr_index + 1) % len(runtimes)
            if rt.is_available:
                return rt
        return None

    async def _fetch_candidates(
        self
    ) -> Tuple[List[Dict[str, Any]], Dict[int, List[int]], set]:
        """Fetch and filter dispatchable issues."""
        issues = await self.gitea.list_issues(state="open")
        dep_map = build_dependency_map(issues)
        done_nums = collect_done_numbers(issues)
        candidates = filter_candidates(issues, dep_map, done_nums)
        return candidates, dep_map, done_nums

    async def poll_and_dispatch(self) -> List[int]:
        """Run one dispatch cycle. Returns list of dispatched issue numbers."""
        if self._paused or not self._has_capacity():
            return []

        candidates, dep_map, done_nums = await self._fetch_candidates()
        if not candidates:
            return []

        dispatched = []
        for issue in candidates:
            if not self._has_capacity():
                break

            runtime = self._select_runtime()
            if not runtime:
                break

            if await self._dispatch_issue(issue, runtime):
                dispatched.append(issue["number"])
        return dispatched

    async def _dispatch_issue(self, issue: Dict[str, Any], runtime: RuntimeState) -> bool:
        """Dispatch a single issue to a runtime. Returns True on success."""
        num = issue["number"]
        rt_type = runtime.runtime_type

        # Re-verify candidate state
        fresh = await self.gitea.get_issue(num)
        labels = [lbl.get("name", "") for lbl in fresh.get("labels", [])]
        agent_labels = extract_agent_labels(labels)
        if not agent_labels or agent_labels[0] != "agent:unassigned":
            return False

        # Transition to agent:assigned
        try:
            await self.gitea.transition_label(num, "agent:assigned")
        except Exception:
            return False

        # Verify transition
        updated = await self.gitea.get_issue(num)
        updated_labels = [lbl.get("name", "") for lbl in updated.get("labels", [])]
        if "agent:assigned" not in updated_labels:
            return False

        # Create attempt record
        attempt_num = len([a for a in self.attempts if a.issue_number == num]) + 1
        branch = branch_name(num, attempt_num, rt_type)
        wt_path = worktree_path(self.config.worktree_root, num, attempt_num, rt_type)

        attempt = RuntimeAttempt(
            issue_number=num,
            attempt_number=attempt_num,
            runtime_type=rt_type,
            branch=branch,
            worktree_path=str(wt_path),
            label_at_dispatch="agent:assigned",
        )
        self.attempts.append(attempt)
        runtime.assigned_issues.append(num)

        # Setup worktree
        try:
            await setup_worktree(
                repo_root=Path("."),
                worktree_path=wt_path,
                branch=branch,
                base_ref=self.config.dispatch_base_ref,
            )
        except Exception:
            runtime.assigned_issues.pop()
            self.attempts.pop()
            return False

        # Build and send prompt
        dependencies = parse_dependencies(issue)
        prompt = build_full_prompt(
            self.config, rt_type, issue,
            branch=branch,
            worktree_path=str(wt_path),
            dependencies=dependencies,
        )

        # Launch runtime process
        proc = await launch_runtime(
            self.config, rt_type, issue,
            wt_path, prompt,
            branch=branch,
        )
        if proc:
            attempt.pid = proc.pid

        return True

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    @property
    def is_paused(self) -> bool:
        return self._paused
