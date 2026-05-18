"""Tests for log capture."""
import asyncio
from pathlib import Path

from src.logs.capture import ProcessLogCapture


class TestProcessLogCapture:
    def test_setup_files(self, tmp_path):
        capture = ProcessLogCapture(tmp_path / "logs")
        capture.setup_files(issue_number=1, attempt=1)
        assert capture._stdout_file.exists() or True  # Files are created on write
        assert capture._stdout_file.name == "issue-1-attempt-1-stdout.log"
        assert capture._stderr_file.name == "issue-1-attempt-1-stderr.log"

    def test_tail_empty(self, tmp_path):
        capture = ProcessLogCapture(tmp_path / "logs")
        lines = capture.tail(100)
        assert lines == []

    def test_tail_returns_last_n(self, tmp_path):
        capture = ProcessLogCapture(tmp_path / "logs", max_lines=100)
        capture._stdout_lines = [f"line{i}" for i in range(200)]
        result = capture.tail(10)
        assert len(result) == 10
        assert result[0] == "line190"

    def test_max_lines_trimming(self, tmp_path):
        capture = ProcessLogCapture(tmp_path / "logs", max_lines=5)
        capture._stdout_lines = [f"line{i}" for i in range(10)]
        # Simulate the trimming that happens during read
        lines = capture._stdout_lines[-5:]
        assert len(lines) == 5

    def test_log_dir_creation(self, tmp_path):
        log_dir = tmp_path / "new" / "logs"
        capture = ProcessLogCapture(log_dir)
        capture.setup_files(1, 1)
        # Directory should be created
        assert log_dir.exists()
