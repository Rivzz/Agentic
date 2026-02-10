#!/usr/bin/env python3
"""
Claude Code hook: Stop
Forces Claude to update claude-progress.txt (always) and tasks.json (if needed)
before finishing a response.

Compares file modification times against a marker timestamp written by the
UserPromptSubmit hook (review_context.py) to detect whether files were
updated during the current turn.

Safety: max 2 blocks per turn to prevent infinite loops.
"""

import json
import os
import sys


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        payload = {}

    project_root = payload.get("cwd", "")
    if not project_root:
        project_root = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )

    hooks_dir = os.path.join(project_root, ".claude", "hooks")
    marker_file = os.path.join(hooks_dir, ".last_prompt_time")
    counter_file = os.path.join(hooks_dir, ".stop_block_count")

    # ── Read the prompt timestamp ──────────────────────────────────────
    try:
        with open(marker_file, "r") as f:
            prompt_time = float(f.read().strip())
    except (FileNotFoundError, ValueError):
        # No marker means the companion hook hasn't run yet; let through
        sys.exit(0)

    # ── Read & enforce block counter (max 2 per turn) ──────────────────
    try:
        with open(counter_file, "r") as f:
            block_count = int(f.read().strip())
    except (FileNotFoundError, ValueError):
        block_count = 0

    if block_count >= 2:
        # Safety valve: reset and let through to avoid infinite loops
        _safe_remove(counter_file)
        sys.exit(0)

    # ── Check claude-progress.txt ──────────────────────────────────────
    progress_file = os.path.join(project_root, "claude-progress.txt")
    progress_updated = _was_modified_after(progress_file, prompt_time)

    # ── Check tasks.json ───────────────────────────────────────────────
    tasks_file = os.path.join(project_root, "tasks.json")
    tasks_updated = _was_modified_after(tasks_file, prompt_time)

    # ── Decision: block only if claude-progress.txt wasn't touched ─────
    if not progress_updated:
        # Increment block counter
        with open(counter_file, "w") as f:
            f.write(str(block_count + 1))

        missing: list[str] = []
        missing.append(
            "claude-progress.txt — REQUIRED: update with what was done this turn"
        )
        if not tasks_updated:
            missing.append(
                "tasks.json — update if any task status or steps changed"
            )

        reason = (
            "STOP BLOCKED: You MUST update these files before finishing:\n"
            + "\n".join(f"  • {m}" for m in missing)
            + "\n\nWrite to claude-progress.txt summarising the current session state. "
            "Update tasks.json if any task was added, modified, or completed."
        )
        json.dump({"decision": "block", "reason": reason}, sys.stdout)
    else:
        # Turn is clean — reset counter
        _safe_remove(counter_file)

    sys.exit(0)


# ── Helpers ────────────────────────────────────────────────────────────────

def _was_modified_after(filepath: str, timestamp: float) -> bool:
    """Return True if *filepath* exists and was modified after *timestamp*."""
    try:
        return os.path.getmtime(filepath) > timestamp
    except OSError:
        return False


def _safe_remove(path: str) -> None:
    """Remove a file, ignoring errors if it doesn't exist."""
    try:
        os.remove(path)
    except OSError:
        pass


if __name__ == "__main__":
    main()
