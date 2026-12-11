#!/usr/bin/env python3
"""Strip secrets and account-specific identifiers from a Make.com blueprint export.

Usage:
    python3 scripts/sanitize_blueprint.py INPUT.json OUTPUT.json

Make exports include connection IDs, webhook/mailhook URLs, Google Sheet IDs,
OpenAI assistant IDs and email addresses. This walks the whole JSON tree,
replaces those values with REDACTED, writes the cleaned file, and prints what
it changed. It exits with code 2 if anything secret-looking remains after
cleaning, so it can be used as a pre-commit check.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any

REDACTED = "REDACTED"

# Keys whose values are always account-specific, whatever they contain.
SENSITIVE_KEYS = {
    "__imtconn__",      # Make connection reference
    "__imthook__",      # Make webhook/mailhook reference
    "connection",
    "account",
    "hook",
    "apikey",
    "api_key",
    "token",
    "access_token",
    "secret",
    "password",
    "spreadsheetid",
    "spreadsheet",
    "sheetid",
    "databaseid",
    "pageid",
    "channel",
    "channelid",
    "assistantid",
    "assistant_id",
    "fileid",
    "folderid",
    "shareddrive",      # Google shared drive ID
    "database",         # Notion database ID
    "to",
    "cc",
    "bcc",
    "from",
    "email",
}

# Patterns that are sensitive wherever they appear inside a string.
PATTERNS = [
    ("make hook url", re.compile(r"https?://hook\.[a-z0-9.-]*make\.com/\S+", re.I)),
    ("mailhook address", re.compile(r"[a-z0-9._%+-]+@hook\.[a-z0-9.-]*make\.com", re.I)),
    ("email address", re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", re.I)),
    ("openai assistant id", re.compile(r"\basst_[A-Za-z0-9]{8,}\b")),
    ("openai file id", re.compile(r"\bfile-[A-Za-z0-9]{8,}\b")),
    ("openai api key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("google sheet url", re.compile(r"https?://docs\.google\.com/spreadsheets/d/[A-Za-z0-9_-]+\S*", re.I)),
    ("make scenario id", re.compile(r'(?<=scenario_id\\": \\")\d+|(?<=scenario_id": ")\d+')),
    ("uuid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)),
    ("google shared drive id", re.compile(r"\b0A[A-Za-z0-9_-]{17}\b")),
    ("google id", re.compile(r"\b1[A-Za-z0-9_-]{32,}\b")),
    ("notion id", re.compile(r"\b[0-9a-f]{32}\b", re.I)),
]

# Patterns before this index are distinctive enough to fail the leftover check.
# The two broad ID patterns after it can match ordinary text, so they only redact.
LEFTOVER_CHECKS = len(PATTERNS) - 2

# Make's own placeholders ({{1.subject}}) are workflow logic, not data: keep them.
MAKE_MAPPING = re.compile(r"^\{\{.*\}\}$", re.S)


def _redact_string(value: str, path: str, report: list[str]) -> str:
    if MAKE_MAPPING.match(value.strip()):
        return value
    cleaned = value
    for label, pattern in PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(REDACTED, cleaned)
            report.append(f"{path}: {label}")
    return cleaned


def sanitize(node: Any, path: str = "$", report: list[str] | None = None) -> Any:
    """Return a cleaned copy of node. Appends one line per change to report."""
    if report is None:
        report = []
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            child = f"{path}.{key}"
            if key.lower() in SENSITIVE_KEYS and value not in (None, "", [], {}):
                if isinstance(value, str) and MAKE_MAPPING.match(value.strip()):
                    out[key] = value
                    continue
                out[key] = REDACTED if not isinstance(value, (dict, list)) else _blank(value)
                report.append(f"{child}: sensitive key")
            else:
                out[key] = sanitize(value, child, report)
        return out
    if isinstance(node, list):
        return [sanitize(item, f"{path}[{i}]", report) for i, item in enumerate(node)]
    if isinstance(node, str):
        return _redact_string(node, path, report)
    return node


def _blank(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _blank(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_blank(v) for v in value]
    return REDACTED


def leftovers(node: Any) -> list[str]:
    """Secret-looking strings still present after sanitizing (should be empty)."""
    found: list[str] = []
    text = json.dumps(node)
    for label, pattern in PATTERNS[:LEFTOVER_CHECKS]:
        if pattern.search(text):
            found.append(label)
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 1
    with open(argv[1], encoding="utf-8") as fh:
        data = json.load(fh)
    report: list[str] = []
    cleaned = sanitize(data, report=report)
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump(cleaned, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    for line in report:
        print(f"redacted {line}")
    print(f"{len(report)} value(s) redacted -> {argv[2]}")
    remaining = leftovers(cleaned)
    if remaining:
        print("STILL PRESENT: " + ", ".join(remaining), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
