"""Worktree and branch management for dispatch attempts."""
from __future__ import annotations

import asyncio
from pathlib import Path


def branch_name(issue_number: int, attempt: int, agent_type: str) -> str:
    """Generate branch name for a dispatch attempt."""
    return f"agent/issue-{issue_number}-attempt-{attempt}-{agent_type}"


def worktree_path(root: Path, issue_number: int, attempt: int, agent_type: str) -> Path:
    """Generate worktree path for a dispatch attempt."""
    return root / str(issue_number) / f"attempt-{attempt}-{agent_type}"


async def setup_worktree(
    repo_root: Path,
    worktree_path: Path,
    branch: str,
    base_ref: str = "origin/master",
) -> Path:
    """Create a fresh worktree for a dispatch attempt.

    1. Fetch latest.
    2. Create branch from base_ref.
    3. Add worktree pointing to branch.

    Returns the absolute worktree path.
    """
    worktree_path.parent.mkdir(parents=True, exist_ok=True)

    # Fetch latest
    await _run_git(repo_root, "fetch", "origin")

    # Create branch from base ref
    try:
        await _run_git(repo_root, "branch", "-D", branch)
    except RuntimeError:
        pass  # branch doesn't exist yet
    await _run_git(repo_root, "branch", branch, base_ref)

    # Add worktree pointing to branch
    await _run_git(repo_root, "worktree", "add", str(worktree_path), branch)

    return worktree.resolve()


async def cleanup_worktree(repo_root: Path, worktree_path: Path, branch: str):
    """Remove a worktree and its branch."""
    await _run_git(repo_root, "worktree", "remove", "--force", str(worktree_path))
    await _run_git(repo_root, "branch", "-D", branch)


async def git_diff_summary(worktree_path: Path) -> str:
    """Get a short git diff summary for activity detection."""
    try:
        result = await _run_git(worktree_path, "diff", "--stat")
        return result
    except Exception:
        return ""


async def _run_git(cwd: Path, *args: str) -> str:
    """Run a git command and return stdout."""
    proc = await asyncio.create_subprocess_exec(
        "git", *args,
        cwd=str(cwd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {stderr.decode(errors='replace')}")
    return stdout.decode()
