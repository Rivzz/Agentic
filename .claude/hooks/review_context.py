#!/usr/bin/env python3
"""
Claude Code hook: UserPromptSubmit
Forces Claude to review claude-progress.txt, tasks.json, and CLAUDE.md
on every prompt by injecting their contents as additional context.

Reads the hook payload from stdin, then outputs JSON with
additionalContext containing the contents of each file.
"""

import json
import os
import sys
import time

# Files to inject (relative to project root)
CONTEXT_FILES = [
    "claude-progress.txt",
    "tasks.json",
    "CLAUDE.md",
]


def read_file_safe(path: str) -> str | None:
    """Read a file, returning None if it doesn't exist or can't be read."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, PermissionError, OSError):
        return None


def main() -> None:
    # Consume stdin (required by hook protocol)
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        payload = {}

    # Determine project root from cwd in payload, or fall back to script location
    project_root = payload.get("cwd", "")
    if not project_root:
        project_root = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )

    # Write timestamp marker for the Stop hook (enforce_updates.py)
    hooks_dir = os.path.join(project_root, ".claude", "hooks")
    os.makedirs(hooks_dir, exist_ok=True)
    marker_file = os.path.join(hooks_dir, ".last_prompt_time")
    try:
        with open(marker_file, "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass
    # Reset the block counter for the new turn
    counter_file = os.path.join(hooks_dir, ".stop_block_count")
    try:
        os.remove(counter_file)
    except OSError:
        pass

    # Build context from each file
    sections: list[str] = []
    for filename in CONTEXT_FILES:
        filepath = os.path.join(project_root, filename)
        content = read_file_safe(filepath)
        if content and content.strip():
            sections.append(
                f"=== {filename} ===\n{content.strip()}"
            )
        else:
            sections.append(
                f"=== {filename} ===\n[File not found or empty - create if needed]"
            )

    context = (
        "<user-prompt-submit-hook>\n"
        "MANDATORY CONTEXT REVIEW: You MUST acknowledge and consider "
        "the following project files before responding.\n\n"
        + "\n\n".join(sections)
        + "\n</user-prompt-submit-hook>"
    )

    # Output the additionalContext via hookSpecificOutput
    result = {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context,
        }
    }

    json.dump(result, sys.stdout)
    sys.exit(0)


if __name__ == "__main__":
    main()
