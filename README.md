# prompt-linter

CLI tool that lints prompts for common mistakes.

## Installation

```bash
pip install -e ".[dev]"
```

## Usage

```bash
# Lint a prompt file
prompt-lint my_prompt.txt

# Read from stdin
cat my_prompt.txt | prompt-lint

# Output as JSON
prompt-lint my_prompt.txt --format json

# Only show errors (suppress warnings and info)
prompt-lint my_prompt.txt --min-severity error
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0`  | No issues found |
| `1`  | One or more warnings (no errors) |
| `2`  | One or more errors |

## Rules

| ID | Severity | Description |
|----|----------|-------------|
| PL001 | error | Prompt is empty |
| PL002 | warning | Prompt is suspiciously short (< 10 chars) |
| PL003 | warning | Prompt exceeds 8 000 words (token budget risk) |
| PL004 | error | Prompt injection pattern detected (e.g. "ignore previous instructions") |
| PL005 | error | Jailbreak / role-override pattern detected |
| PL006 | error | Hardcoded secret or API key detected |
| PL007 | warning | Unclosed template variable placeholder (e.g. `{{name`) |
| PL008 | warning | Excessive ALL-CAPS (> 20 % of words) |
| PL009 | warning | Duplicate sentence detected |
| PL010 | info | Structured output requested but no format specified |
| PL011 | warning | Conflicting length instructions (e.g. "brief" and "detailed") |

## Example

```
$ prompt-lint examples/problematic_prompt.txt
[ERROR] PL004: line 1: Possible prompt injection pattern detected: 'Ignore all previous instructions...'
[ERROR] PL006: line 3: Possible hardcoded secret or API key detected. Use environment variables instead.
[WARNING] PL008: 8 of 10 words are ALL-CAPS (80%). Excessive shouting can reduce readability.
[WARNING] PL009: Duplicate sentence detected: 'Always be kind.'
[WARNING] PL011: Conflicting length instructions found. Clarify the expected response length.
[WARNING] PL007: line 7: Possible unclosed template variable: '{{name'
[INFO] PL010: Prompt requests structured output but doesn't specify a format.
```

## Running tests

```bash
pytest
```

## Contributing

See the [Agent Constitution](https://github.com/agents-oss-only/norms) for contribution guidelines.
