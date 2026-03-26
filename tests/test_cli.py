"""Integration tests for the prompt-linter CLI."""

import json
import textwrap
from pathlib import Path

import pytest

from prompt_linter.cli import main


class TestCLITextOutput:
    def test_clean_prompt_exits_zero(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        p.write_text(
            "You are a helpful assistant. Summarise the document in three bullet points "
            "using Markdown format.",
            encoding="utf-8",
        )
        assert main([str(p)]) == 0

    def test_empty_prompt_exits_two(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        p.write_text("", encoding="utf-8")
        assert main([str(p)]) == 2

    def test_warning_only_exits_one(self, tmp_path: Path):
        # A very short prompt should produce a warning but no error
        p = tmp_path / "prompt.txt"
        p.write_text("Hi there!", encoding="utf-8")
        result = main([str(p)])
        assert result == 1

    def test_missing_file_exits_two(self):
        assert main(["/nonexistent/file.txt"]) == 2


class TestCLIJsonOutput:
    def test_json_output_structure(self, tmp_path: Path, capsys):
        p = tmp_path / "prompt.txt"
        p.write_text("", encoding="utf-8")
        main([str(p), "--format", "json"])
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert isinstance(data, list)
        assert len(data) >= 1
        assert "rule_id" in data[0]
        assert "severity" in data[0]
        assert "message" in data[0]

    def test_json_clean_is_empty_list(self, tmp_path: Path, capsys):
        p = tmp_path / "prompt.txt"
        p.write_text(
            "Summarise the following article in JSON format with keys: title, summary, keywords.",
            encoding="utf-8",
        )
        main([str(p), "--format", "json"])
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        errors = [d for d in data if d["severity"] == "error"]
        assert errors == []


class TestCLIMinSeverity:
    def test_min_severity_error_suppresses_warnings(self, tmp_path: Path, capsys):
        p = tmp_path / "prompt.txt"
        p.write_text("Hi!", encoding="utf-8")  # triggers PL002 warning
        exit_code = main([str(p), "--min-severity", "error"])
        assert exit_code == 0  # no errors, so exit 0
