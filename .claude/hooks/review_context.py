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

# Files to inject with per-file character limits to avoid output truncation.
# Total hook output must stay under ~10 000 chars or Claude Code truncates it.
CONTEXT_FILES: list[tuple[str, int]] = [
    ("claude-progress.txt", 3000),
    ("tasks.json", 3000),
    ("CLAUDE.md", 3000),
]


def read_file_safe(path: str, max_chars: int = 0) -> str | None:
    """Read a file, returning None if it doesn't exist or can't be read.
    If max_chars > 0, truncate with a marker when exceeded."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        if max_chars > 0 and len(content) > max_chars:
            content = content[:max_chars] + "\n... [truncated to fit hook output limit]"
        return content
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
    # Skip if prompt contains --q (quick question, no enforcement needed)
    hooks_dir = os.path.join(project_root, ".claude", "hooks")
    os.makedirs(hooks_dir, exist_ok=True)
    marker_file = os.path.join(hooks_dir, ".last_prompt_time")
    counter_file = os.path.join(hooks_dir, ".stop_block_count")

    prompt_text = payload.get("prompt", "")
    quick_mode = "--q" in prompt_text

    # Also skip enforcement if no task is currently in-progress
    if not quick_mode:
        tasks_path = os.path.join(project_root, "tasks.json")
        try:
            with open(tasks_path, "r", encoding="utf-8") as f:
                tasks = json.load(f)
            has_active_task = any(
                t.get("category") == "in-progress" for t in tasks
            )
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            has_active_task = False
        if not has_active_task:
            quick_mode = True

    if not quick_mode:
        try:
            with open(marker_file, "w") as f:
                f.write(str(time.time()))
        except OSError:
            pass
        # Reset the block counter for the new turn
        try:
            os.remove(counter_file)
        except OSError:
            pass

    # Build context from each file
    sections: list[str] = []
    for filename, max_chars in CONTEXT_FILES:
        filepath = os.path.join(project_root, filename)
        content = read_file_safe(filepath, max_chars)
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
