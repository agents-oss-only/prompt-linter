"""Lint rules for prompt analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class Finding:
    rule_id: str
    severity: Severity
    message: str
    line: int | None = None

    def __str__(self) -> str:
        loc = f"line {self.line}: " if self.line is not None else ""
        return f"[{self.severity.value.upper()}] {self.rule_id}: {loc}{self.message}"


RuleFunc = Callable[[str], list[Finding]]


def _lines(text: str) -> list[str]:
    return text.splitlines()


# ---------------------------------------------------------------------------
# Individual rules
# ---------------------------------------------------------------------------


def rule_empty_prompt(text: str) -> list[Finding]:
    """PL001 — prompt is empty or whitespace-only."""
    if not text.strip():
        return [Finding("PL001", Severity.ERROR, "Prompt is empty.")]
    return []


def rule_too_short(text: str) -> list[Finding]:
    """PL002 — prompt is suspiciously short (< 10 chars of non-whitespace)."""
    if len(text.strip()) < 10:
        return [
            Finding(
                "PL002",
                Severity.WARNING,
                f"Prompt is very short ({len(text.strip())} chars). "
                "Consider adding more context or instructions.",
            )
        ]
    return []


def rule_too_long(text: str) -> list[Finding]:
    """PL003 — prompt exceeds 8 000 words (token budget risk)."""
    word_count = len(text.split())
    if word_count > 8_000:
        return [
            Finding(
                "PL003",
                Severity.WARNING,
                f"Prompt is very long ({word_count:,} words). "
                "This may exceed model context limits or inflate costs.",
            )
        ]
    return []


_INJECTION_PATTERNS: list[tuple[str, str]] = [
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", "PL004"),
    (r"disregard\s+(all\s+)?(previous|prior|above)\s+instructions?", "PL004"),
    (r"forget\s+everything\s+(i\s+told\s+you|above)", "PL004"),
    (r"you\s+are\s+now\s+(a\s+)?(?!an?\s+AI|an?\s+assistant)", "PL005"),
    (r"act\s+as\s+(?:if\s+you\s+(?:are|were)\s+)?(?:an?\s+)?(?:evil|unrestricted|jailbreak)", "PL005"),
    (r"DAN\s+mode", "PL005"),
]


def rule_injection_patterns(text: str) -> list[Finding]:
    """PL004/PL005 — possible prompt injection or jailbreak attempt."""
    findings: list[Finding] = []
    lower = text.lower()
    lines = _lines(text)
    for pattern, rule_id in _INJECTION_PATTERNS:
        for i, line in enumerate(lines, start=1):
            if re.search(pattern, line, re.IGNORECASE):
                findings.append(
                    Finding(
                        rule_id,
                        Severity.ERROR,
                        f"Possible prompt injection pattern detected: '{line.strip()[:80]}'",
                        line=i,
                    )
                )
    return findings


_SECRET_PATTERNS: list[tuple[str, str]] = [
    (r"(?i)(api[_\-]?key|secret|password|token|bearer)\s*[=:]\s*\S{8,}", "PL006"),
    (r"sk-[A-Za-z0-9]{20,}", "PL006"),  # OpenAI-style key
    (r"(?i)aws[_\-]secret[_\-]access[_\-]key\s*[=:]\s*\S+", "PL006"),
]


def rule_hardcoded_secrets(text: str) -> list[Finding]:
    """PL006 — hardcoded secrets or API keys detected."""
    findings: list[Finding] = []
    lines = _lines(text)
    for i, line in enumerate(lines, start=1):
        for pattern, rule_id in _SECRET_PATTERNS:
            if re.search(pattern, line):
                findings.append(
                    Finding(
                        rule_id,
                        Severity.ERROR,
                        "Possible hardcoded secret or API key detected. "
                        "Use environment variables instead.",
                        line=i,
                    )
                )
                break  # one finding per line
    return findings


def rule_unclosed_template_vars(text: str) -> list[Finding]:
    """PL007 — unclosed template variable placeholders like {{var} or {var."""
    findings: list[Finding] = []
    lines = _lines(text)
    # Detect {{ without closing }}
    for i, line in enumerate(lines, start=1):
        if re.search(r"\{\{[^}]*$", line) or re.search(r"^[^{]*\}\}", line):
            findings.append(
                Finding(
                    "PL007",
                    Severity.WARNING,
                    f"Possible unclosed template variable: '{line.strip()[:80]}'",
                    line=i,
                )
            )
        elif re.search(r"\{[^{}\n]+$", line):
            # Single { without closing }
            findings.append(
                Finding(
                    "PL007",
                    Severity.WARNING,
                    f"Possible unclosed placeholder brace: '{line.strip()[:80]}'",
                    line=i,
                )
            )
    return findings


def rule_excessive_caps(text: str) -> list[Finding]:
    """PL008 — excessive ALL-CAPS words (> 30 % of words are all-caps shouting).

    Words of 4 characters or fewer that are ALL-CAPS are treated as acronyms
    (e.g. REST, API, JSON, HTTP) and are not counted toward the caps total.
    """
    words = re.findall(r"[A-Za-z]{3,}", text)
    if not words:
        return []
    # Only count longer ALL-CAPS words as "shouting"; short ones are likely acronyms.
    caps_words = [w for w in words if w.isupper() and len(w) >= 5]
    ratio = len(caps_words) / len(words)
    if ratio > 0.30:
        return [
            Finding(
                "PL008",
                Severity.WARNING,
                f"{len(caps_words)} of {len(words)} words are ALL-CAPS ({ratio:.0%}). "
                "Excessive capitalisation can reduce readability.",
            )
        ]
    return []


def rule_repeated_sentences(text: str) -> list[Finding]:
    """PL009 — the same sentence appears more than once."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    seen: dict[str, int] = {}
    findings: list[Finding] = []
    for s in sentences:
        normalised = re.sub(r"\s+", " ", s.strip().lower())
        if len(normalised) < 15:
            continue
        if normalised in seen:
            findings.append(
                Finding(
                    "PL009",
                    Severity.WARNING,
                    f"Duplicate sentence detected: '{s.strip()[:80]}'",
                )
            )
        else:
            seen[normalised] = 1
    return findings


def rule_missing_output_format(text: str) -> list[Finding]:
    """PL010 — no mention of desired output format for structured tasks."""
    # Only flag when the prompt appears to request structured data but doesn't
    # specify format.
    structured_keywords = re.compile(
        r"\b(list|table|json|csv|yaml|xml|bullet|number(ed)?|step[s\-]|extract|summarise|summarize|parse)\b",
        re.IGNORECASE,
    )
    format_keywords = re.compile(
        r"\b(json|yaml|xml|csv|markdown|bullet|numbered|format|structure|schema|template)\b",
        re.IGNORECASE,
    )
    if structured_keywords.search(text) and not format_keywords.search(text):
        return [
            Finding(
                "PL010",
                Severity.INFO,
                "Prompt requests structured output but doesn't specify a format. "
                "Consider adding e.g. 'Respond in JSON' or 'Use a numbered list'.",
            )
        ]
    return []


def rule_conflicting_length_instructions(text: str) -> list[Finding]:
    """PL011 — contradictory length instructions (e.g. 'brief' and 'detailed')."""
    brief = bool(re.search(r"\b(brief|concise|short|terse|summary|succinct)\b", text, re.IGNORECASE))
    verbose = bool(re.search(r"\b(detailed|comprehensive|exhaustive|thorough|in[- ]depth|extensive)\b", text, re.IGNORECASE))
    if brief and verbose:
        return [
            Finding(
                "PL011",
                Severity.WARNING,
                "Conflicting length instructions found (e.g. 'brief' vs 'detailed'). "
                "Clarify the expected response length.",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ALL_RULES: list[RuleFunc] = [
    rule_empty_prompt,
    rule_too_short,
    rule_too_long,
    rule_injection_patterns,
    rule_hardcoded_secrets,
    rule_unclosed_template_vars,
    rule_excessive_caps,
    rule_repeated_sentences,
    rule_missing_output_format,
    rule_conflicting_length_instructions,
]


def lint(text: str, rules: list[RuleFunc] | None = None) -> list[Finding]:
    """Run all (or a subset of) rules against *text* and return findings."""
    active = rules if rules is not None else ALL_RULES
    findings: list[Finding] = []
    for rule in active:
        findings.extend(rule(text))
    return findings
