"""Prompt template rendering for runtime dispatch."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader, TemplateNotFound


def render_prompt(
    template_path: str,
    context: Dict[str, Any],
) -> str:
    """Render a prompt template with issue context.

    Args:
        template_path: Path to the Jinja2 template file.
        context: Variables to pass to the template.
    """
    tpl_path = Path(template_path)
    if not tpl_path.exists():
        return ""

    env = Environment(
        loader=FileSystemLoader(str(tpl_path.parent)),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    try:
        template = env.get_template(tpl_path.name)
        return template.render(**context)
    except TemplateNotFound:
        # Fall back to reading as plain text
        return tpl_path.read_text()


def build_prompt_context(
    issue: Dict[str, Any],
    repo_info: Dict[str, str],
    branch: str = "",
    worktree_path: str = "",
    dependencies: list[int] = None,
    dependency_context: list[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build context for prompt templates."""
    return {
        "issue_number": issue.get("number"),
        "issue_title": issue.get("title"),
        "issue_body": issue.get("body", ""),
        "issue_labels": [lbl.get("name", "") for lbl in issue.get("labels", [])],
        "repo_owner": repo_info.get("owner", ""),
        "repo_name": repo_info.get("repo", ""),
        "repo_clone_url": repo_info.get("clone_url", ""),
        "branch": branch,
        "worktree_path": worktree_path,
        "dependencies": dependencies or [],
        "dependency_context": dependency_context or [],
    }
