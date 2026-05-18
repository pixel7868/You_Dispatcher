"""Tests for restart recovery."""
import pytest
from unittest.mock import AsyncMock

from src.dispatch.recovery import scan_stale_assigned, recover_running_state


def _make_issue(number, agent_label):
    return {
        "number": number,
        "labels": [{"name": agent_label}, {"name": "P1"}],
    }


class TestScanStaleAssigned:
    @pytest.mark.asyncio
    async def test_finds_stale_assigned(self):
        issues = [
            _make_issue(1, "agent:assigned"),
            _make_issue(2, "agent:running"),
            _make_issue(3, "agent:assigned"),
        ]
        gitea = AsyncMock()
        gitea.list_issues = AsyncMock(return_value=issues)
        result = await scan_stale_assigned(gitea)
        assert sorted(result) == [1, 3]

    @pytest.mark.asyncio
    async def test_no_stale(self):
        issues = [
            _make_issue(1, "agent:running"),
            _make_issue(2, "agent:done"),
        ]
        gitea = AsyncMock()
        gitea.list_issues = AsyncMock(return_value=issues)
        result = await scan_stale_assigned(gitea)
        assert result == []


class TestRecoverRunningState:
    @pytest.mark.asyncio
    async def test_recovers_states(self):
        issues = [
            _make_issue(1, "agent:assigned"),
            _make_issue(2, "agent:running"),
            _make_issue(3, "agent:reviewing"),
        ]
        gitea = AsyncMock()
        gitea.list_issues = AsyncMock(return_value=issues)
        result = await recover_running_state(gitea)
        assert result[1] == "agent:assigned"
        assert result[2] == "agent:running"
        assert result[3] == "agent:reviewing"

    @pytest.mark.asyncio
    async def test_ignores_no_agent_labels(self):
        issues = [
            {"number": 1, "labels": [{"name": "P1"}]},
            {"number": 2, "labels": [{"name": "bug"}]},
        ]
        gitea = AsyncMock()
        gitea.list_issues = AsyncMock(return_value=issues)
        result = await recover_running_state(gitea)
        assert result == {}
