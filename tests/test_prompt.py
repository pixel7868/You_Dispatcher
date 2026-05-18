"""Tests for prompt rendering."""
from src.runtime.prompt import build_prompt_context, render_prompt


class TestBuildPromptContext:
    def test_basic_context(self):
        issue = {"number": 1, "title": "Test", "body": "Body", "labels": [{"name": "P1"}]}
        repo = {"owner": "o", "repo": "r", "clone_url": "url"}
        ctx = build_prompt_context(issue, repo)
        assert ctx["issue_number"] == 1
        assert ctx["issue_title"] == "Test"
        assert ctx["issue_labels"] == ["P1"]

    def test_branch_worktree_context(self):
        issue = {"number": 1, "title": "T", "body": "", "labels": []}
        repo = {"owner": "o", "repo": "r", "clone_url": ""}
        ctx = build_prompt_context(
            issue, repo,
            branch="agent/issue-1-attempt-1-claude",
            worktree_path="/wt/1/attempt-1-claude",
            dependencies=[42],
        )
        assert ctx["branch"] == "agent/issue-1-attempt-1-claude"
        assert ctx["worktree_path"] == "/wt/1/attempt-1-claude"
        assert ctx["dependencies"] == [42]

    def test_empty_labels(self):
        issue = {"number": 1, "title": "T", "body": "", "labels": []}
        repo = {}
        ctx = build_prompt_context(issue, repo)
        assert ctx["issue_labels"] == []
        assert ctx["repo_owner"] == ""


class TestRenderPrompt:
    def test_missing_template_returns_empty(self):
        result = render_prompt("/nonexistent/template.md", {})
        assert result == ""
