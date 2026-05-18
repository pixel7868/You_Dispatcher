"""Tests for candidate selection."""
from src.candidate.selector import sort_key, filter_candidates, skip_reason


def _make_issue(number, labels, body=""):
    return {
        "number": number,
        "title": f"Issue {number}",
        "body": body,
        "labels": [{"name": name} for name in labels],
    }


class TestSortKey:
    def test_p0_before_p1(self):
        i_p0 = _make_issue(10, ["agent:unassigned", "P0"])
        i_p1 = _make_issue(5, ["agent:unassigned", "P1"])
        assert sort_key(i_p0) < sort_key(i_p1)

    def test_same_priority_lower_number_first(self):
        i_5 = _make_issue(5, ["agent:unassigned", "P1"])
        i_10 = _make_issue(10, ["agent:unassigned", "P1"])
        assert sort_key(i_5) < sort_key(i_10)


class TestFilterCandidates:
    def test_filters_by_labels(self):
        issues = [
            _make_issue(1, ["agent:unassigned", "P1"]),
            _make_issue(2, ["agent:assigned", "P1"]),
            _make_issue(3, ["agent:unassigned"]),  # no priority
        ]
        result = filter_candidates(issues, {}, set())
        assert len(result) == 1
        assert result[0]["number"] == 1

    def test_filters_by_dependency(self):
        issues = [
            _make_issue(1, ["agent:unassigned", "P1"]),
            _make_issue(2, ["agent:unassigned", "P2"], "Depends-On: #1"),
        ]
        deps = {1: [], 2: [1]}
        result = filter_candidates(issues, deps, set())
        # Issue 2 blocked by #1 which is not done
        assert all(i["number"] != 2 for i in result)

    def test_dependency_satisfied(self):
        issues = [
            _make_issue(1, ["agent:done", "P1"]),
            _make_issue(2, ["agent:unassigned", "P2"]),
        ]
        deps = {1: [], 2: [1]}
        result = filter_candidates(issues, deps, {1})
        # Issue 2 should be candidate since #1 is done
        # But issue 1 has agent:done, not agent:unassigned, so filtered out
        assert len(result) == 1
        assert result[0]["number"] == 2

    def test_empty_when_no_candidates(self):
        issues = [
            _make_issue(1, ["agent:done", "P1"]),
            _make_issue(2, ["agent:running", "P1"]),
        ]
        result = filter_candidates(issues, {}, set())
        assert result == []


class TestSkipReason:
    def test_valid_candidate_no_reason(self):
        issue = _make_issue(1, ["agent:unassigned", "P1"])
        assert skip_reason(issue, {}, set()) is None

    def test_wrong_agent_state(self):
        issue = _make_issue(1, ["agent:assigned", "P1"])
        reason = skip_reason(issue, {}, set())
        assert reason is not None

    def test_blocked_dependency(self):
        issue = _make_issue(2, ["agent:unassigned", "P1"])
        reason = skip_reason(issue, {2: [1]}, set())
        assert reason is not None
        assert "dependencies not done" in reason
