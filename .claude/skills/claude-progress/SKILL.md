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
...

### Previous Session
...

### Project Structure
...

### Tasks Reference
...

### Key Technical Notes
...

## Rotation Instructions

Rotate the previous 'What Was Done This Session' into 'Previous Session' overwriting the old 'Previous Session'

Keep file from exceeding 150 total lines

You are allowed to drop 'Previous Session" detail if space is needed, but keep the header

You are allowed to trim some entries from 'Tasks Reference' keeping it with at least 3 entries.

## Multi-Agent Awareness

Other agents may complete tasks concurrently in separate worktrees. When writing handoff notes, note any tasks you observed as newly completed on `main` that were not part of your own work. This helps the next agent understand the full current state.