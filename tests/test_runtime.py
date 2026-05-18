"""Tests for runtime registry and error classification."""
import time
from src.runtime.registry import RuntimeState, RuntimeStatus, RuntimeAttempt
from src.runtime.classifier import classify_error, ErrorType, suggested_suspend_hours


class TestRuntimeState:
    def test_default_available(self):
        rt = RuntimeState(runtime_type="claude", config={})
        assert rt.is_available is True
        assert rt.status == RuntimeStatus.AVAILABLE

    def test_suspend(self):
        rt = RuntimeState(runtime_type="claude", config={})
        rt.suspend(hours=5)
        assert rt.is_available is False
        assert rt.status == RuntimeStatus.SUSPENDED

    def test_suspend_expires(self):
        rt = RuntimeState(runtime_type="claude", config={})
        rt.suspend(hours=5)
        rt.suspended_until = time.time() - 1
        assert rt.is_available is True

    def test_active_count(self):
        rt = RuntimeState(runtime_type="claude", config={})
        rt.assigned_issues = [1, 2]
        assert rt.active_count == 2


class TestRuntimeAttempt:
    def test_inactivity_tracking(self):
        attempt = RuntimeAttempt(
            issue_number=1, attempt_number=1, runtime_type="claude",
            branch="test", worktree_path="/test",
        )
        attempt.last_activity_at = time.time() - 120
        assert attempt.inactive_seconds >= 120

    def test_touch_activity(self):
        attempt = RuntimeAttempt(
            issue_number=1, attempt_number=1, runtime_type="claude",
            branch="test", worktree_path="/test",
        )
        attempt.last_activity_at = time.time() - 1000
        attempt.touch_activity()
        assert attempt.inactive_seconds < 1


class TestErrorClassifier:
    def test_quota_error(self):
        assert classify_error("insufficient_quota") == ErrorType.QUOTA

    def test_rate_limit_error(self):
        assert classify_error("429 Too Many Requests") == ErrorType.QUOTA

    def test_network_error(self):
        assert classify_error("Connection refused") == ErrorType.NETWORK

    def test_empty_text(self):
        assert classify_error("") == ErrorType.NONE

    def test_unknown_error(self):
        assert classify_error("something weird happened") == ErrorType.UNKNOWN

    def test_quota_suspend_default(self):
        assert suggested_suspend_hours(ErrorType.QUOTA) == 5.0

    def test_quota_suspend_known(self):
        assert suggested_suspend_hours(ErrorType.QUOTA, known_recover_seconds=7200) == 2.0

    def test_network_no_suspend(self):
        assert suggested_suspend_hours(ErrorType.NETWORK) is None
