"""Configuration loading and validation."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml


class Config:
    """Dispatcher configuration loaded from YAML file."""

    def __init__(self, data: Dict[str, Any]):
        self._data = data

    @classmethod
    def load(cls, path: str | Path = "dispatcher.yaml") -> "Config":
        path = Path(path)
        with open(path) as f:
            data = yaml.safe_load(f) or {}
        return cls(data)

    # --- Gitea ---

    @property
    def gitea_base_url(self) -> str:
        return self._data.get("gitea", {}).get("base_url", "http://localhost:3000")

    @property
    def gitea_owner(self) -> str:
        return self._data.get("gitea", {}).get("owner", "")

    @property
    def gitea_repo(self) -> str:
        return self._data.get("gitea", {}).get("repo", "")

    @property
    def gitea_token(self) -> str:
        env_key = self._data.get("gitea", {}).get("token_env", "GITEA_TOKEN")
        return os.environ.get(env_key, "")

    # --- Dispatch ---

    @property
    def dispatch_single_agent(self) -> bool:
        return self._data.get("dispatch", {}).get("single_agent", True)

    @property
    def dispatch_single_agent_type(self) -> str:
        return self._data.get("dispatch", {}).get("single_agent_type", "codex")

    @property
    def dispatch_multi_agent_strategy(self) -> str:
        return self._data.get("dispatch", {}).get("multi_agent_strategy", "round_robin")

    @property
    def dispatch_max_assigned_tasks(self) -> int:
        return self._data.get("dispatch", {}).get("max_assigned_tasks", 2)

    @property
    def dispatch_timeout_minutes(self) -> int:
        return self._data.get("dispatch", {}).get("dispatch_timeout_minutes", 5)

    @property
    def dispatch_max_attempts(self) -> int:
        return self._data.get("dispatch", {}).get("max_dispatch_attempts", 2)

    @property
    def dispatch_base_ref(self) -> str:
        return self._data.get("dispatch", {}).get("base_ref", "origin/master")

    # --- Scheduler ---

    @property
    def scheduler_mode(self) -> str:
        return self._data.get("scheduler", {}).get("mode", "daemon")

    @property
    def scheduler_poll_interval_seconds(self) -> int:
        return self._data.get("scheduler", {}).get("poll_interval_seconds", 30)

    @property
    def scheduler_assignment_timeout_minutes(self) -> int:
        return self._data.get("scheduler", {}).get("assignment_timeout_minutes", 5)

    @property
    def scheduler_supervision_interval_minutes(self) -> int:
        return self._data.get("scheduler", {}).get("supervision_interval_minutes", 60)

    @property
    def scheduler_api_error_backoff_seconds(self) -> int:
        return self._data.get("scheduler", {}).get("api_error_backoff_seconds", 60)

    @property
    def scheduler_max_api_error_backoff_seconds(self) -> int:
        return self._data.get("scheduler", {}).get("max_api_error_backoff_seconds", 300)

    # --- Runtime Suspension ---

    @property
    def runtime_default_quota_suspend_hours(self) -> int:
        return self._data.get("runtime_suspension", {}).get("default_quota_suspend_hours", 5)

    # --- Worktree ---

    @property
    def worktree_root(self) -> Path:
        return Path(self._data.get("worktree", {}).get("root", "./worktrees"))

    # --- UI ---

    @property
    def ui_enabled(self) -> bool:
        return self._data.get("ui", {}).get("enabled", True)

    @property
    def ui_host(self) -> str:
        return self._data.get("ui", {}).get("host", "127.0.0.1")

    @property
    def ui_port(self) -> int:
        return self._data.get("ui", {}).get("port", 8765)

    @property
    def ui_refresh_interval_seconds(self) -> int:
        return self._data.get("ui", {}).get("refresh_interval_seconds", 2)

    # --- Runtimes ---

    def runtime_config(self, runtime_type: str) -> Dict[str, Any]:
        return self._data.get("runtimes", {}).get(runtime_type, {})

    @property
    def runtime_types(self) -> list[str]:
        return list(self._data.get("runtimes", {}).keys())

    def validate_runtimes(self) -> List[tuple[str, str]]:
        """Validate runtime definitions. Returns list of (runtime_type, error) tuples."""
        errors: List[tuple[str, str]] = []
        for rt_type, rt_cfg in self._data.get("runtimes", {}).items():
            if not rt_cfg.get("command"):
                errors.append((rt_type, "missing 'command'"))
            if not rt_cfg.get("prompt_template_path"):
                errors.append((rt_type, "missing 'prompt_template_path'"))
            prompt_mode = rt_cfg.get("prompt_mode", "stdin")
            if prompt_mode not in ("stdin", "env", "file"):
                errors.append((rt_type, f"invalid prompt_mode: {prompt_mode}"))
        return errors

    # --- Full config for UI ---

    SECRETS_FIELDS = {"token", "token_env", "password", "secret", "api_key", "auth"}

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)

    def to_dict_redacted(self) -> Dict[str, Any]:
        """Return config dict with secret values redacted."""
        result = {}
        for key, value in self._data.items():
            if isinstance(value, dict):
                result[key] = self._redact_dict(value)
            else:
                result[key] = value
        return result

    def _redact_dict(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively redact secret fields from a dict."""
        result = {}
        for k, v in d.items():
            if isinstance(v, dict):
                result[k] = self._redact_dict(v)
            elif k.lower() in self.SECRETS_FIELDS and isinstance(v, str):
                result[k] = "***"
            else:
                result[k] = v
        return result
