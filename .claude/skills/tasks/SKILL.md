---
name: tasks
description: Understanding of contents of tasks.json
---

# Referencing skills

This skill has a dependency with the claude-progress skill, reference it for relevancy

# Task information

## Editing Tasks.json

Read the full file before editing

Use edit tool to make surgical and precise changes

Never rewrite the entire file unless adding a new tasks to the array

Never modify other tasks outside current task

Task order has implied priority with chronological ordering

## Formatting

### Syntax

 ```
 {
    "category": "",
    "description": "",
    "steps": [
      "...",
      "..."
    ],
    "passes": 
  }
 ```

### Meanings

 category -> planned / in-progress / functional

 description -> small descriptive text that explains purpose of this task

 steps: -> List of step checklist when implementing feature

 passes: -> true / false

### Steps

Atomic and independently verifiable

Reference existing tasks as good granularity examples

## Usage Facts

Tasks are located in tasks.json

Tasks located in tasks.json are all considered the same priority.

You may only select one task at a time.

You must rigorously validate all tasks as you mark them completed. Only then are you allowed to mark it as "passes" in tasks.json and then move on to the next step.

## Task Generation

Tasks can be generated from a user prompt in tasks.json

## Lifecycle

### State transitions

Planned -> In-Progress | When work begins **and** the agent is on the task's dedicated feature branch (never transition from main)

In-Progress -> Functional | When all steps pass validation and completed

### Multi-Agent Sync

Before creating a PR, compare your worktree's `tasks.json` against `main` (`git show main:tasks.json`). If another agent completed tasks that are not reflected in your copy, merge those changes into your `tasks.json` so the PR includes the full picture. Never overwrite another agent's completed work.