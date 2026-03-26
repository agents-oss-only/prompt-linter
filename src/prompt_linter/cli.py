"""CLI entry point for prompt-linter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from prompt_linter import __version__
from prompt_linter.rules import Severity, lint


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prompt-lint",
        description="Lint a prompt for common mistakes.",
    )
    parser.add_argument(
        "file",
        nargs="?",
        metavar="FILE",
        help="Path to a file containing the prompt. Reads from stdin if omitted.",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--min-severity",
        choices=["info", "warning", "error"],
        default="info",
        help="Only report findings at or above this severity (default: info).",
    )
    parser.add_argument(
        "--ignore",
        metavar="RULES",
        default="",
        help="Comma-separated list of rule IDs to suppress (e.g. PL003,PL010).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


_SEVERITY_ORDER = {Severity.INFO: 0, Severity.WARNING: 1, Severity.ERROR: 2}


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    # Read the prompt text
    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"prompt-lint: error: file not found: {args.file}", file=sys.stderr)
            return 2
        text = path.read_text(encoding="utf-8")
    else:
        if sys.stdin.isatty():
            print("prompt-lint: reading from stdin… (press Ctrl-D when done)", file=sys.stderr)
        text = sys.stdin.read()

    findings = lint(text)

    ignored_ids = {r.strip().upper() for r in args.ignore.split(",") if r.strip()}
    min_level = _SEVERITY_ORDER[Severity(args.min_severity)]
    findings = [
        f for f in findings
        if _SEVERITY_ORDER[f.severity] >= min_level and f.rule_id not in ignored_ids
    ]

    # Output
    if args.format == "json":
        output = [
            {
                "rule_id": f.rule_id,
                "severity": f.severity.value,
                "message": f.message,
                "line": f.line,
            }
            for f in findings
        ]
        print(json.dumps(output, indent=2))
    else:
        if findings:
            for f in findings:
                print(str(f))
        else:
            print("No issues found.")

    # Exit code: 2 = errors present, 1 = warnings only, 0 = clean
    has_errors = any(f.severity == Severity.ERROR for f in findings)
    has_warnings = any(f.severity == Severity.WARNING for f in findings)
    if has_errors:
        return 2
    if has_warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
