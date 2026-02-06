#!/usr/bin/env python3
"""
Claude Code hook: UserPromptSubmit
Blocks prompts that request dangerous system commands.

Reads JSON from stdin, inspects the "prompt" field, and outputs
a block decision (JSON) if a dangerous pattern is detected.
"""

import json
import re
import sys

# ── Dangerous-command patterns (3 broad categories) ────────────────
DANGEROUS_PATTERNS: list[tuple[re.Pattern, str]] = [
    # 1. System-destructive commands
    (re.compile(
        r"\brm\s+-rf\b"
        r"|\bmkfs\b"
        r"|\bdd\s+.*\bof\s*=\s*/dev/"
        r"|:\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:"
        r"|\bformat\s+[a-z]:"
        r"|\bFormat-Volume\b"
        r"|\bRemove-Item\s+.*-Recurse\s+.*-Force\b"
        r"|\bDROP\s+(DATABASE|TABLE)\b"
        r"|\bTRUNCATE\s+TABLE\b"
        r"|\bshutdown\b|\breboot\b|\bpoweroff\b"
        r"|\bStop-Computer\b|\bRestart-Computer\b"
        r"|\bkill\s+-9\s+-1\b"
        r"|\bcrontab\s+-r\b"
        r"|\breg\s+delete\b"
        r"|\binit\s+[06]\b",
        re.I,
    ), "Blocked: system-destructive command"),

    # 2. Root / privilege escalation
    (re.compile(
        r"\bsudo\s"
        r"|\brunas\s"
        r"|\bchown\s+.*root\b"
        r"|\bchmod\s+.*777\b"
        r"|\bchmod\s+.*\+s\b"
        r"|\buserdel\b"
        r"|\bpasswd\s+-d\b",
        re.I,
    ), "Blocked: root/privilege escalation"),

    # 3. Malicious remote execution
    (re.compile(
        r"\bcurl\b.*\|\s*(ba)?sh\b"
        r"|\bwget\b.*\|\s*(ba)?sh\b"
        r"|\bnc\s.*-e\b"
        r"|\bncat\b.*-e\b"
        r"|\bnetcat\b.*-e\b"
        r"|/dev/tcp/",
        re.I,
    ), "Blocked: remote code execution pattern"),
]


def check_prompt(prompt: str) -> tuple[bool, str]:
    """Return (is_blocked, reason) for the given prompt text."""
    for pattern, reason in DANGEROUS_PATTERNS:
        if pattern.search(prompt):
            return True, reason
    return False, ""


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        sys.exit(0)

    prompt = payload.get("prompt", "")
    blocked, reason = check_prompt(prompt)

    if blocked:
        json.dump({"decision": "block", "reason": reason}, sys.stdout)

    sys.exit(0)


if __name__ == "__main__":
    main()
