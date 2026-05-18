"""CLI runtime launcher."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any, Dict, Optional

from src.config import Config
from src.logs.capture import ProcessLogCapture
from src.runtime.prompt import build_prompt_context, render_prompt


async def launch_runtime(
    config: Config,
    runtime_type: str,
    issue: Dict[str, Any],
    worktree_path: Path,
    prompt: str,
    log_capture: Optional[ProcessLogCapture] = None,
    branch: str = "",
) -> Optional[asyncio.subprocess.Process]:
    """Start a runtime CLI process in a worktree.

    Returns the subprocess handle or None on failure.
    """
    rt_config = config.runtime_config(runtime_type)
    command = rt_config.get("command", runtime_type)
    args = rt_config.get("args", [])

    if not command:
        return None

    prompt_mode = rt_config.get("prompt_mode", "stdin")

    env = os.environ.copy()
    if prompt_mode == "env":
        env["PROMPT_INPUT"] = prompt
    elif prompt_mode == "file":
        prompt_file = worktree_path / ".dispatcher_prompt.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        env["PROMPT_FILE"] = str(prompt_file)
        args = list(args) + ["--prompt-file", str(prompt_file)]

    proc = await asyncio.create_subprocess_exec(
        command, *args,
        cwd=str(worktree_path),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )

    # Send prompt via stdin if configured
    if prompt_mode == "stdin" and proc.stdin:
        try:
            await proc.stdin.write(prompt.encode())
            await proc.stdin.drain()
            await proc.stdin.close()
        except (BrokenPipeError, ConnectionResetError):
            pass

    return proc


def build_launch_command(config: Config, runtime_type: str) -> list[str]:
    """Build the command line for a runtime."""
    rt_config = config.runtime_config(runtime_type)
    command = rt_config.get("command", runtime_type)
    args = rt_config.get("args", [])
    return [command] + list(args)


def build_full_prompt(
    config: Config,
    runtime_type: str,
    issue: Dict[str, Any],
    branch: str = "",
    worktree_path: str = "",
    dependencies: list[int] = None,
) -> str:
    """Render the full prompt for a dispatch attempt."""
    rt_config = config.runtime_config(runtime_type)
    template_path = rt_config.get("prompt_template_path", "")

    repo_info = {
        "owner": config.gitea_owner,
        "repo": config.gitea_repo,
        "clone_url": f"{config.gitea_base_url}/{config.gitea_owner}/{config.gitea_repo}.git",
    }

    context = build_prompt_context(
        issue, repo_info,
        branch=branch,
        worktree_path=worktree_path,
        dependencies=dependencies,
    )

    if template_path:
        return render_prompt(template_path, context)
    # Fallback: build a simple text prompt
    lines = [f"Issue #{issue.get('number')}: {issue.get('title')}", ""]
    body = issue.get("body", "")
    if body:
        lines.append(body)
    return "\n".join(lines)
