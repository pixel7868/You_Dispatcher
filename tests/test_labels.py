"""Tests for label validation and transitions."""
import pytest
from src.labels.validator import (
    validate_agent_state,
    validate_priority,
    validate_candidate_labels,
    capacity_labels,
    extract_agent_labels,
    extract_priority_labels,
)
from src.labels.transitions import validate_transition, prepare_new_labels


class TestExtractLabels:
    def test_extract_agent_labels(self):
        assert extract_agent_labels(["agent:unassigned", "P1", "ready-for-agent"]) == ["agent:unassigned"]

    def test_extract_no_agent_labels(self):
        assert extract_agent_labels(["P1", "bug"]) == []

    def test_extract_multiple_agent_labels(self):
        labels = ["agent:assigned", "agent:running", "P1"]
        assert extract_agent_labels(labels) == ["agent:assigned", "agent:running"]

    def test_extract_priority_labels(self):
        assert extract_priority_labels(["P1", "agent:unassigned", "bug"]) == ["P1"]


class TestValidateAgentState:
    def test_valid_single_agent_label(self):
        valid, label, err = validate_agent_state(["agent:unassigned", "P1"])
        assert valid is True
        assert label == "agent:unassigned"
        assert err is None

    def test_no_agent_label(self):
        valid, label, err = validate_agent_state(["P1", "bug"])
        assert valid is False
        assert label is None

    def test_multiple_agent_labels(self):
        valid, label, err = validate_agent_state(["agent:assigned", "agent:running", "P1"])
        assert valid is False

    def test_unknown_agent_label(self):
        valid, label, err = validate_agent_state(["agent:unknown", "P1"])
        assert valid is False


class TestValidatePriority:
    def test_valid_priority(self):
        valid, label, err = validate_priority(["P2", "agent:unassigned"])
        assert valid is True
        assert label == "P2"

    def test_no_priority(self):
        valid, label, err = validate_priority(["agent:unassigned"])
        assert valid is False

    def test_multiple_priority(self):
        valid, label, err = validate_priority(["P1", "P2", "agent:unassigned"])
        assert valid is False


class TestValidateCandidateLabels:
    def test_valid_candidate(self):
        valid, reason = validate_candidate_labels(["agent:unassigned", "P1", "ready-for-agent"])
        assert valid is True
        assert reason == ""

    def test_wrong_agent_state(self):
        valid, reason = validate_candidate_labels(["agent:assigned", "P1"])
        assert valid is False

    def test_no_priority(self):
        valid, reason = validate_candidate_labels(["agent:unassigned"])
        assert valid is False


class TestCapacityLabels:
    def test_capacity_labels_contain_assigned(self):
        assert "agent:assigned" in capacity_labels()

    def test_capacity_labels_contain_running(self):
        assert "agent:running" in capacity_labels()

    def test_capacity_labels_exclude_reviewing(self):
        assert "agent:reviewing" not in capacity_labels()


class TestTransitions:
    def test_valid_transition_unassigned_to_assigned(self):
        ok, reason = validate_transition("agent:unassigned", "agent:assigned")
        assert ok is True

    def test_invalid_transition(self):
        ok, reason = validate_transition("agent:done", "agent:assigned")
        assert ok is False

    def test_transition_assigned_to_running(self):
        ok, reason = validate_transition("agent:assigned", "agent:running")
        assert ok is True

    def test_prepare_new_labels(self):
        current = ["P1", "ready-for-agent", "agent:unassigned"]
        new, changed = prepare_new_labels(current, "agent:assigned")
        assert "agent:assigned" in new
        assert "agent:unassigned" not in new
        assert changed is True

    def test_prepare_new_labels_preserves_non_agent(self):
        current = ["P1", "ready-for-agent", "agent:unassigned"]
        new, _ = prepare_new_labels(current, "agent:assigned")
        assert "P1" in new
        assert "ready-for-agent" in new


class TestSourceOfTruth:
    """Verify agent:* labels are mutually exclusive and exhaustive per design."""

    def test_all_agent_labels_known(self):
        """All agent labels are recognized by validator."""
        from src.labels.validator import AGENT_LABELS
        expected = {
            "agent:unassigned", "agent:assigned", "agent:running",
            "agent:reviewing", "agent:done", "agent:failed",
        }
        assert AGENT_LABELS == expected

    def test_each_agent_label_validates(self):
        """Each agent:* label passes individual validation."""
        for label in ["agent:unassigned", "agent:assigned", "agent:running",
                       "agent:reviewing", "agent:done", "agent:failed"]:
            valid, lbl, err = validate_agent_state([label])
            assert valid is True, f"{label} should be valid"
            assert lbl == label
