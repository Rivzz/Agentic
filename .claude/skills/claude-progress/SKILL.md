---
name: claude-progress
description: Understanding of contents of claude-progress.txt
---

# Referencing skills

This skill has a dependency with the tasks skill, reference it for relevancy

# Claude-progress.txt information

## Requirements

150 lines or less

Remove redundant or repeated information

Only transfer the absolute essentials to the notes

Focus on current state of the project as a future starting point

Reference where we are in the tasks.json

Only add visuals or graphs if pertinent to the actual task completed for future tasks.

## Purpose

Write handoff notes to the next agent context

Be descriptive, but concise

Give a little summary or starting point to the next agent that comes along to work on the tasks

Direct the next agent in the task that should be completed next

Keep track of project tasks and tackle them one at a time

## Template and Structure

### Current State
...

### What Was Done This Session
#### Task N: <task description>
- bullet points of what was done for this task

### Previous Session
#### Task N: <task description>
- bullet points of what was done for this task

### Project Structure
...

### Tasks Reference (auto-generated from tasks.json)
...

### Key Technical Notes
...

### Suggested Future Tasks
...

## Tasks Reference Rules

The `### Tasks Reference (auto-generated from tasks.json)` section is **derived data** — always regenerate it from `tasks.json` rather than editing it manually. This eliminates duplication and prevents stale references when multiple agents work concurrently.

When writing Tasks Reference, read `tasks.json` and produce a compact summary of all tasks grouped by status.

## Session Notes Convention

Session sections (`What Was Done This Session` and `Previous Session`) must use **task-scoped sub-headers**:

```
### What Was Done This Session
#### Task 21: Add weather integration
- implemented weather API fetch
- added forecast overlay to crowd predictions
```

Each `#### Task N: <description>` block is an atomic unit that can be merged independently when syncing from main. This replaces free-form bullets that are impossible to merge cleanly.

## Rotation Instructions

Rotate the previous 'What Was Done This Session' task sub-sections into 'Previous Session', overwriting the old 'Previous Session'

Keep file from exceeding 150 total lines

You are allowed to drop 'Previous Session' task sub-sections oldest-first if space is needed, but keep the header

Do not manually trim Tasks Reference — it is auto-generated from tasks.json each time

## Multi-Agent Sync Procedure

When syncing `claude-progress.txt` at end-of-context (TASKMAN step 5):

1. Run `git show main:claude-progress.txt` — if this fails, skip the rest (you are the first agent)
2. Compare main's session sections against yours. Merge any `#### Task N: ...` sub-sections from main that are **not** in your file into your `### Previous Session`, appending a `(merged from main)` marker to the sub-header
3. Regenerate `### Tasks Reference (auto-generated from tasks.json)` from the already-merged `tasks.json`
4. Update `### Current State` counts to reflect the merged task totals
5. Enforce the 150-line limit — trim `### Previous Session` sub-sections oldest-first
6. **Backward compatibility:** if main's file uses old-format (no `####` sub-headers), treat its entire session content as a single `#### Tasks (pre-migration)` block and merge it as-is