# CLAUDE.md

Disneyland Data Acquisition CLI — fetches live wait times, schedules, crowd levels, and plans optimal ride routes for Disneyland Resort parks via free public APIs. Python stdlib only, no pip dependencies.

## Commands

```bash
python src/disney_cli.py                    # interactive mode
python src/disney_cli.py waits [park]       # wait times (park: disneyland | dl | dca)
python src/disney_cli.py plan-route --park disneyland --arrive 09:00 --hours 8 --must-rides "Space Mountain,Matterhorn"
python src/disney_cli.py crowd-level [park]

python -m pytest src/test_plan_route_edge_cases.py -v   # run tests
python .claude/skills/disney-data/fetch.py [park] [waits|schedule|live|children]  # raw API data
```

## Code Style

- Python stdlib only — no pip, no venv, no external packages
- Single-file CLI architecture: `src/disney_cli.py` (~930 lines) is the single source of truth
- Snake_case everywhere, no type annotations, no docstrings on internal functions
- Unknown API rides get safe defaults: 3 min duration, "small" tier, "unknown" zone
- `EXCLUDED_ATTRACTIONS` (33 entries) filters non-rides from route planning
- Route planner: nearest-neighbor greedy minimizing `(walk_time + wait_time)`, must-rides get 0.3x score multiplier, zone-based walking times

## Critical Rules

- **init.sh sync**: `.claude/scripts/init.sh` embeds a copy of `disney_cli.py` — when you modify the CLI, update both files
- **No external deps**: stdlib only (`urllib.request`, `json`, `datetime`)
- **Worktree flow**: new tasks use `git worktree add ../worktree-<slug> -b feature/<slug> main`, PRs target main

## Architecture

- `src/disney_cli.py` — Main CLI (all logic, API calls, route planner, static park data, ASCII header)
- `src/test_plan_route_edge_cases.py` — Edge-case unit tests (mocked, no live API)
- `.claude/scripts/init.sh` — Bootstrap script (embeds CLI source, must stay in sync)
- `tasks/task-NN-slug.json` — Per-task files (source of truth for task state)
- `progress/_project.md` — Static project sections (structure, tech notes, future tasks)
- `progress/task-NN-slug.md` — Per-task session notes
- `scripts/aggregate.py` — Regenerates `claude-progress.txt` from per-task files
- `claude-progress.txt` — Auto-generated aggregate from `progress/` and `tasks/`

### Deep Documentation

@.claude/agents/TASKMAN.md
@.claude/agents/INITIALIZER.md
@.claude/skills/disney-data/SKILL.md
@.claude/skills/tasks/SKILL.md
@.claude/skills/claude-progress/SKILL.md
@.claude/docs/hooks.md
