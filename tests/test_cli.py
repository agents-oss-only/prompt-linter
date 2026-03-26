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


class TestCLIIgnoreFlag:
    def test_ignore_single_rule(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        p.write_text("Hi!", encoding="utf-8")  # triggers PL002 warning
        # Ignoring PL002 should suppress the only finding → exit 0
        assert main([str(p), "--ignore", "PL002"]) == 0

    def test_ignore_multiple_rules(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        # "extract" (7 chars) triggers PL002 (short, < 10 chars) and PL010 (structured, no format)
        p.write_text("extract", encoding="utf-8")
        # Without ignore: PL002 warning → exit 1
        assert main([str(p)]) == 1
        # Ignoring both PL002 and PL010 → exit 0
        assert main([str(p), "--ignore", "PL002,PL010"]) == 0

    def test_ignore_error_rule(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        # Empty triggers PL001 (error) and PL002 (warning). Ignore both → exit 0.
        p.write_text("", encoding="utf-8")
        # Without ignore: exit 2
        assert main([str(p)]) == 2
        # Ignoring both PL001 and PL002 → exit 0
        assert main([str(p), "--ignore", "PL001,PL002"]) == 0

    def test_ignore_unknown_rule_is_noop(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        p.write_text("Hi!", encoding="utf-8")  # triggers PL002
        # Ignoring a non-existent rule ID should have no effect
        assert main([str(p), "--ignore", "PL999"]) == 1

    def test_ignore_case_insensitive(self, tmp_path: Path):
        p = tmp_path / "prompt.txt"
        p.write_text("Hi!", encoding="utf-8")  # triggers PL002
        # Lower-case rule ID should still match
        assert main([str(p), "--ignore", "pl002"]) == 0

    def test_ignore_reflected_in_json_output(self, tmp_path: Path, capsys):
        p = tmp_path / "prompt.txt"
        p.write_text("Hi!", encoding="utf-8")  # triggers PL002
        main([str(p), "--format", "json", "--ignore", "PL002"])
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        rule_ids = [d["rule_id"] for d in data]
        assert "PL002" not in rule_ids
