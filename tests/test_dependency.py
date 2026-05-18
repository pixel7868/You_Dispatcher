"""Tests for dependency resolution."""
from src.dependency.resolver import parse_dependencies, build_dependency_map, collect_done_numbers


def _make_issue(number, labels, body=""):
    return {"number": number, "body": body, "labels": [{"name": n} for n in labels]}


class TestParseDependencies:
    def test_no_dependencies(self):
        issue = {"number": 1, "body": "Just a regular issue"}
        assert parse_dependencies(issue) == []

    def test_single_dependency(self):
        issue = {"number": 2, "body": "Depends-On: #1"}
        assert parse_dependencies(issue) == [1]

    def test_multiple_dependencies(self):
        issue = {"number": 3, "body": "Depends-On: #1, #2"}
        assert parse_dependencies(issue) == [1, 2]

    def test_empty_body(self):
        issue = {"number": 1, "body": None}
        assert parse_dependencies(issue) == []

    def test_depends_on_in_middle_of_body(self):
        body = """Some description

Depends-On: #5, #10

More details here"""
        issue = {"number": 3, "body": body}
        assert parse_dependencies(issue) == [5, 10]


class TestBuildDependencyMap:
    def test_builds_map(self):
        issues = [
            {"number": 1, "body": "", "labels": []},
            {"number": 2, "body": "Depends-On: #1", "labels": []},
        ]
        result = build_dependency_map(issues)
        assert result[1] == []
        assert result[2] == [1]


class TestCollectDoneNumbers:
    def test_collects_done(self):
        issues = [
            _make_issue(1, ["agent:done", "P1"]),
            _make_issue(2, ["agent:running", "P1"]),
            _make_issue(3, ["agent:done", "P2"]),
        ]
        assert collect_done_numbers(issues) == {1, 3}

    def test_no_done(self):
        issues = [_make_issue(1, ["agent:running", "P1"])]
        assert collect_done_numbers(issues) == set()
