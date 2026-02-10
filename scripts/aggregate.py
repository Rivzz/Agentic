#!/usr/bin/env python3
"""
Aggregation script: regenerates claude-progress.txt from per-task source
files in tasks/ and progress/ directories.

Eliminates merge conflicts when multiple agents work in parallel by ensuring
each agent only edits files scoped to its own task.

Usage:
    python scripts/aggregate.py              # regenerate claude-progress.txt
    python scripts/aggregate.py --check      # verify generated file matches sources (exit 1 if stale)
"""

import glob
import json
import os
import re
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASKS_DIR = os.path.join(ROOT, "tasks")
PROGRESS_DIR = os.path.join(ROOT, "progress")
PROGRESS_TXT = os.path.join(ROOT, "claude-progress.txt")


# ── Task aggregation ─────────────────────────────────────────────────────────

def _extract_id_from_filename(filepath):
    """Extract numeric ID from task-NN-slug.json filename."""
    basename = os.path.basename(filepath)
    match = re.match(r"task-(\d+)-", basename)
    if match:
        return int(match.group(1))
    return None


def _load_task_files():
    """Load all per-task JSON files, sorted by ID."""
    pattern = os.path.join(TASKS_DIR, "task-*.json")
    files = sorted(glob.glob(pattern), key=lambda f: _extract_id_from_filename(f) or 0)
    tasks = []
    for filepath in files:
        with open(filepath, "r", encoding="utf-8") as f:
            task = json.load(f)
        task["_source"] = os.path.basename(filepath)
        tasks.append(task)
    return tasks


def _detect_and_fix_duplicate_ids(tasks):
    """Auto-renumber duplicate IDs. Returns list of renumber messages."""
    messages = []
    seen = {}
    for task in tasks:
        tid = task.get("id")
        if tid in seen:
            # Collision detected
            pass
        else:
            seen[tid] = task

    # Check for actual duplicates
    id_counts = {}
    for task in tasks:
        tid = task.get("id")
        id_counts[tid] = id_counts.get(tid, 0) + 1

    has_duplicates = any(count > 1 for count in id_counts.values())
    if not has_duplicates:
        return messages

    # Renumber: sort by id then slug, assign sequential IDs
    next_id = 1
    for task in tasks:
        old_id = task.get("id")
        if old_id != next_id:
            source = task.get("_source", "unknown")
            messages.append(f"Renumbered: {source} id {old_id} -> {next_id}")
            task["id"] = next_id
            # Write back to source file
            source_path = os.path.join(TASKS_DIR, source)
            if os.path.exists(source_path):
                write_data = {k: v for k, v in task.items() if k != "_source"}
                with open(source_path, "w", encoding="utf-8") as f:
                    json.dump(write_data, f, indent=2)
                    f.write("\n")
        next_id += 1

    return messages


def load_tasks():
    """Read per-task files, resolve duplicates. Returns (tasks_array, messages).
    Task data is used by progress aggregation to build the Tasks Reference."""
    tasks = _load_task_files()
    messages = _detect_and_fix_duplicate_ids(tasks)

    # Strip internal _source field
    output = []
    for task in tasks:
        clean = {k: v for k, v in task.items() if k != "_source"}
        output.append(clean)

    messages.append(f"Loaded {len(output)} tasks from tasks/")
    return output, messages


# ── Progress aggregation ─────────────────────────────────────────────────────

def _extract_task_id_from_progress(filepath):
    """Extract numeric ID from task-NN-slug.md filename."""
    basename = os.path.basename(filepath)
    match = re.match(r"task-(\d+)-", basename)
    if match:
        return int(match.group(1))
    return None


def _generate_tasks_reference(tasks):
    """Generate the Tasks Reference section from task data."""
    lines = ["### Tasks Reference (auto-generated from tasks/*.json)"]

    # Group by category
    functional = [t for t in tasks if t.get("category") == "functional"]
    in_progress = [t for t in tasks if t.get("category") == "in-progress"]
    planned = [t for t in tasks if t.get("category") == "planned"]

    if functional:
        # Compact display for functional tasks
        ids = [str(t["id"]) for t in functional]
        if len(ids) > 5:
            lines.append(f"Tasks {ids[0]}-{ids[-1]}: [functional] with passes: true")
        else:
            for t in functional:
                desc = t.get("description", "")[:60]
                lines.append(f"Task {t['id']}: [functional] \"{desc}\" - PASSES")

    for t in in_progress:
        desc = t.get("description", "")[:60]
        lines.append(f"Task {t['id']}: [in-progress] \"{desc}\"")

    for t in planned:
        desc = t.get("description", "")[:60]
        lines.append(f"Task {t['id']}: [planned] \"{desc}\"")

    return "\n".join(lines)


def aggregate_progress(tasks, check_only=False):
    """Read progress/_project.md + per-task progress files, write claude-progress.txt.
    Returns messages."""
    messages = []

    # Read project-level static sections
    project_file = os.path.join(PROGRESS_DIR, "_project.md")
    try:
        with open(project_file, "r", encoding="utf-8") as f:
            project_content = f.read().strip()
    except FileNotFoundError:
        project_content = ""
        messages.append("Warning: progress/_project.md not found")

    # Read per-task progress files, sorted by task ID
    pattern = os.path.join(PROGRESS_DIR, "task-*.md")
    task_files = sorted(
        glob.glob(pattern),
        key=lambda f: _extract_task_id_from_progress(f) or 0
    )

    task_sections = []
    for filepath in task_files:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read().strip()
        if content:
            task_sections.append(content)

    # Generate tasks reference from aggregated tasks
    tasks_ref = _generate_tasks_reference(tasks)

    # Assemble the full progress file
    # Split _project.md at "### Key Technical Notes" to insert task notes + tasks ref before it
    split_marker = "### Key Technical Notes"
    if split_marker in project_content:
        idx = project_content.index(split_marker)
        top_section = project_content[:idx].rstrip()
        bottom_section = project_content[idx:].strip()
    else:
        top_section = project_content
        bottom_section = ""

    parts = []
    if top_section:
        parts.append(top_section)

    # Insert per-task session notes after Previous Session
    if task_sections:
        parts.append("\n".join(task_sections))

    # Add tasks reference before footer sections
    parts.append(tasks_ref)

    # Add footer sections (Key Technical Notes, Suggested Future Tasks)
    if bottom_section:
        parts.append(bottom_section)

    new_content = "\n\n".join(parts) + "\n"

    if check_only:
        try:
            with open(PROGRESS_TXT, "r", encoding="utf-8") as f:
                existing = f.read()
            if existing != new_content:
                messages.append("claude-progress.txt is STALE — run aggregate.py to update")
        except FileNotFoundError:
            messages.append("claude-progress.txt does not exist — run aggregate.py to create")
    else:
        with open(PROGRESS_TXT, "w", encoding="utf-8") as f:
            f.write(new_content)
        line_count = new_content.count("\n")
        messages.append(f"Wrote claude-progress.txt ({line_count} lines)")

    return messages


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    check_only = "--check" in sys.argv

    if not os.path.isdir(TASKS_DIR):
        print(f"Error: {TASKS_DIR} directory not found", file=sys.stderr)
        sys.exit(1)
    if not os.path.isdir(PROGRESS_DIR):
        print(f"Error: {PROGRESS_DIR} directory not found", file=sys.stderr)
        sys.exit(1)

    all_messages = []

    # Load tasks (needed for Tasks Reference section in progress)
    tasks, task_messages = load_tasks()
    all_messages.extend(task_messages)

    # Aggregate progress
    progress_messages = aggregate_progress(tasks, check_only=check_only)
    all_messages.extend(progress_messages)

    # Print results
    for msg in all_messages:
        print(msg)

    # Exit with error code if --check found staleness
    if check_only:
        stale = any("STALE" in m or "does not exist" in m for m in all_messages)
        sys.exit(1 if stale else 0)


if __name__ == "__main__":
    main()
