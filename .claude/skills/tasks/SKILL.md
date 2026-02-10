---
name: tasks
description: Understanding of per-task files in tasks/ directory
---

# Referencing skills

This skill has a dependency with the claude-progress skill, reference it for relevancy

# Task information

## Per-Task File Architecture

Tasks are stored as individual JSON files in the `tasks/` directory. This eliminates merge conflicts when multiple agents work in parallel — each agent only edits its own task file.

### File naming convention

`tasks/task-{NN}-{slug}.json` where NN is zero-padded ID and slug is a kebab-case description.

Examples:
- `tasks/task-01-initialization.json`
- `tasks/task-24-weather-integration.json`

### Aggregate file

`claude-progress.txt` in the project root is **auto-generated** by `scripts/aggregate.py`. Never edit it directly — edit the per-task source files instead.

## Editing Per-Task Files

Edit only your own task's file — never modify other agents' task files

Use the Edit tool for surgical changes to your task file

To create a new task: glob `tasks/task-*.json` to find the highest ID, create `task-{N+1}-slug.json`

## Formatting

### Syntax

```json
{
  "id": 1,
  "category": "planned",
  "description": "Short description of the task",
  "steps": [
    "Step 1...",
    "Step 2..."
  ],
  "passes": false
}
```

### Meanings

 id -> unique numeric identifier, matches filename prefix

 category -> planned / in-progress / functional

 description -> small descriptive text that explains purpose of this task

 steps -> List of step checklist when implementing feature

 passes -> true / false

### Steps

Atomic and independently verifiable

Reference existing tasks as good granularity examples

## Usage Facts

Tasks are stored as individual files in `tasks/`

Task data from `tasks/*.json` is injected by `review_context.py` hook for at-a-glance task awareness

Task order is determined by numeric ID (chronological priority)

You may only select one task at a time

You must rigorously validate all tasks as you mark them completed. Only then are you allowed to mark it as "passes" and then move on to the next step.

After editing your task file, run `python scripts/aggregate.py` to regenerate `claude-progress.txt`

## Task Generation

To create a new task:
1. Glob `tasks/task-*.json` to find the highest existing ID
2. Create `tasks/task-{N+1}-slug.json` with the next sequential ID
3. Run `python scripts/aggregate.py` to update `claude-progress.txt`

## Lifecycle

### State transitions

Planned -> In-Progress | When work begins **and** the agent is on the task's dedicated feature branch (never transition from main)

In-Progress -> Functional | When all steps pass validation and completed

### Parallel Safety

Each agent edits only its own `tasks/task-NN-slug.json` file. No manual sync step is needed — per-task files merge cleanly regardless of PR merge order. The `aggregate.py` script handles duplicate ID collisions by auto-renumbering.
