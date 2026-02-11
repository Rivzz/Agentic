#!/usr/bin/env python3
"""
Claude Code hook: Stop
Forces Claude to update progress files (always) and task files (if needed)
before finishing a response.

Compares file modification times against a marker timestamp written by the
UserPromptSubmit hook (review_context.py) to detect whether files were
updated during the current turn.

Safety: max 2 blocks per turn to prevent infinite loops.
"""

import json
import os
import sys
import threading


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

    # ── Check progress/ directory for modifications ────────────────────
    progress_dir = os.path.join(project_root, "progress")
    progress_updated = _dir_modified_after(progress_dir, prompt_time)

    # ── Check tasks/ directory for modifications ─────────────────────
    tasks_dir = os.path.join(project_root, "tasks")
    tasks_updated = _dir_modified_after(tasks_dir, prompt_time)

    # ── Decision: block only if claude-progress.txt wasn't touched ─────
    if not progress_updated:
        # Increment block counter
        with open(counter_file, "w") as f:
            f.write(str(block_count + 1))

        missing: list[str] = []
        missing.append(
            "progress/ — REQUIRED: update your progress/task-NN.md or progress/_project.md with what was done this turn"
        )
        if not tasks_updated:
            missing.append(
                "tasks/task-NN.json — update if any task status or steps changed"
            )

        reason = (
            "STOP BLOCKED: You MUST update these files before finishing:\n"
            + "\n".join(f"  • {m}" for m in missing)
            + "\n\nUpdate your progress/task-NN.md file with session notes. "
            "Update tasks/task-NN.json if any task was added, modified, or completed. "
            "Then run: python scripts/aggregate.py"
        )
        json.dump({"decision": "block", "reason": reason}, sys.stdout)
    else:
        # Turn is clean — reset counter
        _safe_remove(counter_file)
        # Play notification sound if a task was just completed
        if tasks_updated and _any_task_completed(tasks_dir, prompt_time):
            _play_ping()

    sys.exit(0)


# ── Helpers ────────────────────────────────────────────────────────────────

def _dir_modified_after(dirpath: str, timestamp: float) -> bool:
    """Return True if any file in *dirpath* was modified after *timestamp*."""
    try:
        for entry in os.listdir(dirpath):
            fpath = os.path.join(dirpath, entry)
            if os.path.isfile(fpath) and os.path.getmtime(fpath) > timestamp:
                return True
    except OSError:
        pass
    return False


def _any_task_completed(tasks_dir: str, timestamp: float) -> bool:
    """Return True if any task file modified after *timestamp* has passes=true."""
    try:
        for entry in os.listdir(tasks_dir):
            if not entry.endswith(".json"):
                continue
            fpath = os.path.join(tasks_dir, entry)
            if not os.path.isfile(fpath) or os.path.getmtime(fpath) <= timestamp:
                continue
            try:
                with open(fpath, "r") as f:
                    task = json.load(f)
                if task.get("passes") is True and task.get("category") == "functional":
                    return True
            except (json.JSONDecodeError, OSError):
                continue
    except OSError:
        pass
    return False


def _play_ping() -> None:
    """Play a short notification beep on Windows (non-blocking)."""
    def _beep():
        try:
            import winsound
            # Three ascending tones: task-complete jingle
            winsound.Beep(800, 150)
            winsound.Beep(1000, 150)
            winsound.Beep(1200, 300)
        except Exception:
            pass
    threading.Thread(target=_beep, daemon=True).start()


def _safe_remove(path: str) -> None:
    """Remove a file, ignoring errors if it doesn't exist."""
    try:
        os.remove(path)
    except OSError:
        pass


if __name__ == "__main__":
    main()
