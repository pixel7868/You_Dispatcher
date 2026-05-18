"""Tests for worktree management."""
from pathlib import Path
from src.worktree.manager import branch_name, worktree_path


class TestBranchNaming:
    def test_standard_format(self):
        assert branch_name(1, 1, "claude") == "agent/issue-1-attempt-1-claude"

    def test_different_attempts(self):
        assert branch_name(1, 1, "claude") != branch_name(1, 2, "claude")

    def test_different_runtimes(self):
        assert branch_name(1, 1, "claude") != branch_name(1, 1, "codex")

    def test_different_issues(self):
        assert branch_name(1, 1, "claude") != branch_name(2, 1, "claude")


class TestWorktreePath:
    def test_path_format(self):
        root = Path("/wt")
        expected = root / "1" / "attempt-1-claude"
        assert worktree_path(root, 1, 1, "claude") == expected

    def test_separate_attempts(self):
        root = Path("/wt")
        p1 = worktree_path(root, 1, 1, "claude")
        p2 = worktree_path(root, 1, 2, "claude")
        assert p1 != p2
        assert p1.parent == p2.parent

    def test_separate_issues(self):
        root = Path("/wt")
        p1 = worktree_path(root, 1, 1, "claude")
        p2 = worktree_path(root, 2, 1, "claude")
        assert p1.parent != p2.parent


class TestIdentityUniqueness:
    def test_all_combinations_unique(self):
        """Verify all branch names are unique for different combinations."""
        names = set()
        for issue in [1, 2, 3]:
            for attempt in [1, 2]:
                for rt in ["claude", "codex"]:
                    name = branch_name(issue, attempt, rt)
                    assert name not in names, f"Duplicate: {name}"
                    names.add(name)

    def test_all_paths_unique(self):
        """Verify all worktree paths are unique."""
        root = Path("/wt")
        paths = set()
        for issue in [1, 2, 3]:
            for attempt in [1, 2]:
                for rt in ["claude", "codex"]:
                    p = worktree_path(root, issue, attempt, rt)
                    assert p not in paths, f"Duplicate: {p}"
                    paths.add(p)
