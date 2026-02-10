# Hooks

Three hooks in `.claude/hooks/` enforce project discipline. They run automatically via Claude Code's hook system.

## 1. `user_prompt_submit.py` — Safety Gate

**Event:** UserPromptSubmit (runs before Claude sees each prompt)

Blocks prompts containing dangerous command patterns in three categories:

- **System-destructive** — `rm -rf`, `mkfs`, `dd of=/dev/`, fork bombs, `DROP DATABASE`, `shutdown`, etc.
- **Privilege escalation** — `sudo`, `runas`, `chmod 777`, `chmod +s`, `userdel`, etc.
- **Remote code execution** — `curl | sh`, `wget | sh`, `nc -e`, `/dev/tcp/`, etc.

If a pattern matches, the hook returns `{"decision": "block", "reason": "..."}` and the prompt is rejected.

## 2. `review_context.py` — Context Injection

**Event:** UserPromptSubmit (runs before Claude sees each prompt)

Injects mandatory context on every turn from these sources:

| Source | Char Limit |
|---|---|
| `claude-progress.txt` | 3,000 |
| `tasks/*.json` (individual task files) | 3,000 |
| `CLAUDE.md` | 3,000 |

Files exceeding their limit are truncated with a `[truncated]` marker. Total hook output stays under ~10,000 chars (Claude Code's hook output limit).

**Timestamp handoff:** Also writes `.claude/hooks/.last_prompt_time` (Unix epoch float) and resets `.claude/hooks/.stop_block_count` — both used by the Stop hook below. **Exceptions** (marker/counter are skipped, so the Stop hook lets the response through):
- The prompt contains `--q` as a standalone token (word-boundary match — substrings like `--quality` do not trigger quick mode)
- No task in `tasks/task-*.json` has `"category": "in-progress"` (no active work — enforcement is unnecessary). Checks per-task source files directly, so enforcement kicks in immediately when an agent transitions a task.

## 3. `enforce_updates.py` — Stop Gate

**Event:** Stop (runs when Claude tries to finish a response)

Checks whether any file in `progress/` or `tasks/` was modified after the timestamp written by `review_context.py`. Only source files in `progress/` satisfy the progress check — `claude-progress.txt` alone is not sufficient. If neither directory has updates:

1. Increments `.stop_block_count` and blocks the response
2. Tells Claude to update `progress/task-NN.md` (required) and `tasks/task-NN.json` (if applicable), then run `scripts/aggregate.py`
3. **Safety valve:** After 2 blocks in the same turn, lets the response through to prevent infinite loops

## Hook Interaction Flow

```
User prompt
  → review_context.py checks for --q flag and active tasks (scans tasks/*.json directly)
      → --q present (word-boundary) OR no in-progress task in tasks/: delete stale markers, context injection still runs
      → otherwise: write .last_prompt_time, reset .stop_block_count
  → review_context.py injects file contents as context
  → user_prompt_submit.py checks for dangerous patterns
  → Claude works...
  → enforce_updates.py checks if .last_prompt_time exists
      → Missing (--q mode): response goes through immediately
      → Present: checks if progress/ mtime > .last_prompt_time (source files only, not aggregate)
          → Yes: response goes through
          → No:  block (up to 2x), then safety-valve release
```
