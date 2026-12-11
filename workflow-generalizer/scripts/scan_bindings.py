#!/usr/bin/env python3
"""List candidate project bindings in a workflow document.

Usage:
    python3 scan_bindings.py <file>
    cat workflow.md | python3 scan_bindings.py -

The output is a review aid, not a decision. The agent or user still decides
whether each candidate is an invariant or a binding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS = [
    ("issue/PR", re.compile(r"(?<![\w&])#\d+\b")),
    ("url", re.compile(r"https?://[^\s)>\]`\"']+")),
    (
        "owner/repo or path",
        re.compile(r"(?<![\w/.-])(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\b"),
    ),
    ("env var", re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b")),
    (
        "port/range",
        re.compile(
            r"\b(?:port|端口|localhost:)\s*[:=]?\s*\d{2,5}(?:\s*[~\-–]\s*\d{2,5})?",
            re.IGNORECASE,
        ),
    ),
    (
        "branch context",
        re.compile(r"\b(?:branch|base|target|head|分支)\b[^\n]{0,60}", re.IGNORECASE),
    ),
    (
        "branch target",
        re.compile(
            r"(?:向|到|合并到|推到|push to|merge into|base(?:d)? on)\s+`?([A-Za-z][\w./-]*)`?",
            re.IGNORECASE,
        ),
    ),
    ("command", re.compile(r"`([^`\n]+)`")),
    (
        "agent/model",
        re.compile(
            r"\b(?:codex|claude|gemini|gpt-[A-Za-z0-9.-]+|opus|sonnet|haiku|medium|high|xhigh)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "file path",
        re.compile(
            r"(?<![\w/.-])(?:[\w.-]+/)+[\w.-]+\.(?:json|ya?ml|md|sh|py|tsx?|jsx?|toml|ini)\b"
        ),
    ),
]

ENV_STOP = {
    "HTTP",
    "HTTPS",
    "JSON",
    "YAML",
    "API",
    "URL",
    "URI",
    "PR",
    "QA",
    "DB",
    "UI",
    "ID",
    "AI",
    "CLI",
    "CI",
    "OK",
    "TODO",
    "README",
    "SKILL",
    "AGENTS",
    "CLAUDE",
    "ADR",
    "MVP",
}


def read_text(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    path = argv[1]
    try:
        text = read_text(path)
    except OSError as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return 1

    findings: list[tuple[int, str, str]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        seen: set[tuple[str, str]] = set()
        for category, pattern in PATTERNS:
            for match in pattern.finditer(line):
                value = match.group(1) if match.lastindex else match.group(0)
                value = value.strip()
                if not value:
                    continue
                if category == "env var" and value in ENV_STOP:
                    continue
                key = (category, value)
                if key in seen:
                    continue
                seen.add(key)
                findings.append((line_number, category, value))

    if not findings:
        print("no candidate bindings found; review the workflow manually")
        return 0

    width = max(len(category) for _, category, _ in findings)
    for line_number, category, value in findings:
        print(f"{line_number:>4}  {category:<{width}}  {value}")

    print()
    print(
        f"{len(findings)} candidate(s). For each, ask: would this line still be "
        "true in another project? If it names a project value, it is a binding."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
