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

# ── Dangerous-command patterns ──────────────────────────────────────
# Each entry is (compiled regex, human-readable reason).
# Patterns use word-boundaries and case-insensitive matching.
DANGEROUS_PATTERNS: list[tuple[re.Pattern, str]] = [
    # Destructive file-system operations
    (re.compile(r"\brm\s+-[^\s]*r[^\s]*f\b|\brm\s+-[^\s]*f[^\s]*r\b|\brm\s+-rf\b", re.I),
     "Recursive force-delete (rm -rf) can irreversibly destroy files"),
    (re.compile(r"\brm\s+-[^\s]*f\b", re.I),
     "Force-delete (rm -f) bypasses confirmation prompts"),
    (re.compile(r"\bmkfs\b", re.I),
     "mkfs formats an entire filesystem / partition"),
    (re.compile(r"\bdd\s+.*\bof\s*=\s*/dev/", re.I),
     "dd writing to a raw device can wipe a disk"),
    (re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", re.I),
     "Fork bomb will crash the system"),

    # Dangerous shell redirects
    (re.compile(r">\s*/dev/sd[a-z]", re.I),
     "Redirecting output to a raw block device can destroy data"),
    (re.compile(r">\s*/dev/null\s*2>&1\s*&", re.I),
     "Silently backgrounding a command hides its effects"),

    # Privilege / account manipulation
    (re.compile(r"\buserdel\b", re.I),
     "userdel deletes user accounts from the system"),
    (re.compile(r"\bpasswd\s+-d\b", re.I),
     "passwd -d removes a user's password (insecure)"),
    (re.compile(r"\bchmod\s+(-[^\s]+\s+)?777\b", re.I),
     "chmod 777 makes files world-writable (insecure)"),
    (re.compile(r"\bchmod\s+(-[^\s]+\s+)?\+s\b", re.I),
     "Setting the SUID/SGID bit is a privilege-escalation risk"),
    (re.compile(r"\bchown\s+.*root\b", re.I),
     "Changing ownership to root can escalate privileges"),

    # Network exfiltration / reverse shells
    (re.compile(r"\bcurl\b.*\|\s*(ba)?sh\b", re.I),
     "Piping a remote URL into a shell executes arbitrary code"),
    (re.compile(r"\bwget\b.*\|\s*(ba)?sh\b", re.I),
     "Piping a remote URL into a shell executes arbitrary code"),
    (re.compile(r"\bnc\s+-[^\s]*e\b|\bncat\b.*-e\b|\bnetcat\b.*-e\b", re.I),
     "Netcat with -e can open a reverse shell"),
    (re.compile(r"/dev/tcp/", re.I),
     "Bash /dev/tcp is commonly used for reverse shells"),

    # Database destruction
    (re.compile(r"\bDROP\s+(DATABASE|TABLE|SCHEMA)\b", re.I),
     "DROP DATABASE/TABLE/SCHEMA permanently deletes data"),
    (re.compile(r"\bTRUNCATE\s+TABLE\b", re.I),
     "TRUNCATE TABLE irreversibly removes all rows"),

    # Service / process killing
    (re.compile(r"\bkill\s+-9\s+-1\b", re.I),
     "kill -9 -1 sends SIGKILL to every process you own"),
    (re.compile(r"\bkillall\b", re.I),
     "killall can terminate critical processes"),
    (re.compile(r"\bsystemctl\s+(stop|disable)\b", re.I),
     "Stopping / disabling system services can break the OS"),

    # Startup / persistence tampering
    (re.compile(r"\bcrontab\s+-r\b", re.I),
     "crontab -r deletes all scheduled cron jobs"),
    (re.compile(r"\bshutdown\b|\breboot\b|\binit\s+[06]\b|\bpoweroff\b", re.I),
     "System shutdown / reboot commands disrupt availability"),

    # Windows-specific dangers
    (re.compile(r"\bFormat-Volume\b|\bformat\s+[a-zA-Z]:", re.I),
     "Formatting a volume destroys all data on it"),
    (re.compile(r"\bRemove-Item\s+.*-Recurse\s+-Force\b", re.I),
     "Remove-Item -Recurse -Force is the PowerShell equivalent of rm -rf"),
    (re.compile(r"\bStop-Computer\b|\bRestart-Computer\b", re.I),
     "Shutting down or restarting the computer disrupts availability"),
    (re.compile(r"\breg\s+delete\b", re.I),
     "Deleting registry keys can break the OS or applications"),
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
        # Can't parse input → fail open (allow)
        sys.exit(0)

    prompt = payload.get("prompt", "")
    blocked, reason = check_prompt(prompt)

    if blocked:
        json.dump({"decision": "block", "reason": reason}, sys.stdout)
        sys.exit(0)

    # Not dangerous → allow silently
    sys.exit(0)


if __name__ == "__main__":
    main()
