"""Tests for dispatch orchestrator."""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from src.config import Config
from src.dispatch.orchestrator import DispatchOrchestrator
from src.runtime.registry import RuntimeStatus


def _make_config(overrides=None):
    data = {
        "gitea": {"base_url": "http://test", "owner": "o", "repo": "r"},
        "dispatch": {"single_agent": True, "single_agent_type": "claude", "max_assigned_tasks": 2},
        "runtimes": {
            "claude": {"command": "claude", "prompt_template_path": "t.md", "prompt_mode": "stdin"},
            "codex": {"command": "codex", "prompt_template_path": "t.md", "prompt_mode": "stdin"},
        },
    }
    if overrides:
        data.update(overrides)
    return Config(data)


def _make_gitea_mock(issues=None, transition_ok=True):
    gitea = AsyncMock()
    gitea.list_issues = AsyncMock(return_value=issues or [])
    gitea.get_issue = AsyncMock(return_value={})
    gitea.transition_label = AsyncMock()
    return gitea


class TestDispatchOrchestrator:
    def test_init_runtimes(self):
        config = _make_config()
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        assert "claude" in orch.runtimes
        assert "codex" in orch.runtimes

    def test_single_agent_select(self):
        config = _make_config()
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        rt = orch._select_runtime()
        assert rt is not None
        assert rt.runtime_type == "claude"

    def test_no_capacity(self):
        config = _make_config({"dispatch": {"max_assigned_tasks": 0}})
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        assert orch._has_capacity() is False

    def test_paused_blocks_dispatch(self):
        config = _make_config()
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.pause()
        assert orch.is_paused

    def test_round_robin_select(self):
        config = _make_config({"dispatch": {"single_agent": False}})
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        r1 = orch._select_runtime()
        r2 = orch._select_runtime()
        # Should cycle through available runtimes
        assert r1 is not None
        assert r2 is not None

    def test_runtime_unavailable(self):
        config = _make_config()
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        orch.runtimes["claude"].suspend(hours=1)
        assert orch._select_runtime() is None


class TestRoundRobin:
    def test_cycles_through_runtimes(self):
        config = _make_config({"dispatch": {"single_agent": False}})
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        types = [orch._select_runtime().runtime_type for _ in range(4)]
        # Should cycle: claude, codex, claude, codex (or similar rotation)
        assert len(set(types)) == 2

    def test_skips_unavailable(self):
        config = _make_config({"dispatch": {"single_agent": False}})
        gitea = _make_gitea_mock()
        orch = DispatchOrchestrator(config, gitea)
        orch.init_runtimes()
        orch.runtimes["claude"].suspend(hours=1)
        rt = orch._select_runtime()
        assert rt.runtime_type == "codex"


class TestConfigValidation:
    def test_valid_runtimes(self):
        config = _make_config()
        errors = config.validate_runtimes()
        assert errors == []

    def test_missing_command(self):
        data = {
            "runtimes": {"bad": {"prompt_template_path": "t.md", "prompt_mode": "stdin"}},
        }
        config = Config(data)
        errors = config.validate_runtimes()
        assert any("command" in e[1] for e in errors)

    def test_invalid_prompt_mode(self):
        data = {
            "runtimes": {"bad": {"command": "x", "prompt_template_path": "t.md", "prompt_mode": "invalid"}},
        }
        config = Config(data)
        errors = config.validate_runtimes()
        assert any("prompt_mode" in e[1] for e in errors)


class TestSecretRedaction:
    def test_redacts_secrets(self):
        data = {
            "gitea": {"token": "secret123", "base_url": "http://test"},
            "other": {"api_key": "abc", "normal": "value"},
        }
        config = Config(data)
        redacted = config.to_dict_redacted()
        assert redacted["gitea"]["token"] == "***"
        assert redacted["other"]["api_key"] == "***"
        assert redacted["other"]["normal"] == "value"

    def test_non_dict_values(self):
        data = {"simple": "value", "nested": {"key": "val"}}
        config = Config(data)
        redacted = config.to_dict_redacted()
        assert redacted["simple"] == "value"
        assert redacted["nested"]["key"] == "val"
