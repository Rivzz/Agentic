## Agentic - Disneyland Data Acquisition Interface
Last updated: 2026-02-11

### Current State
Project has a working CLI with redesigned ASCII Mickey ears header, crowd level
calculation, optimal ride route planner, non-ride attraction filtering,
edge-case test suite, DCA trip planning, all 10 plan-route improvement
recommendations, schedule date filter, inline input validation,
consolidated schedule/hours command, cross-park multi-park day planner,
and time-estimation-based multi-park auto-split with must-ride warnings.
26 tasks functional, 0 planned. Test suite: 155 unit tests, all passing.

### What Was Done This Session
<!-- per-task session notes are in progress/task-*.md -->

### Previous Session

### Project Structure
  .claude/scripts/init.sh      - Initialization script (generates CLI)
  .claude/skills/              - Skill definitions (disney-data, claude-progress, tasks)
  .claude/hooks/               - Safety hooks (submit gate, context injection, stop gate)
  src/disney_cli.py            - Main CLI executable (~2398 lines)
  src/test_plan_route_edge_cases.py - Edge-case test suite (155 tests)
  data/raw/YYYY/MM/DD/         - Data storage (created on first save)
  tasks/                       - Per-task JSON files (source of truth)
  progress/                    - Per-task progress files (source of truth)
  scripts/aggregate.py         - Regenerates claude-progress.txt from per-task files
  claude-progress.txt          - Auto-generated from progress/ and tasks/

### Key Technical Notes
- APIs: no auth, ~5 min update frequency
- Python stdlib only, no pip dependencies
- Route planner uses two-phase greedy nearest-neighbor:
  Phase 1 schedules must-rides first, Phase 2 fills with non-must-rides
- _greedy_schedule() is the shared helper used by both phases
- Zone-based walking times (not per-ride matrix) for maintainability
- Unknown rides from API get defaults: 3 min duration, "small" tier, "unknown" zone
- validate_plan_inputs() checks park, time, duration, must-rides offline
- Interactive plan-route validates each input inline as entered
- 'hours' command consolidated into 'schedule' (Task 23)
- Cross-park planner: plan_route_multi() chains single-park planners with
  10-min esplanade walk between parks, auto-splits time by estimated must-ride
  time (walk + 30m wait estimate + ride duration from static data)
- plan_route_multi() warns when must-rides cannot fit in per-park time window
- Must-rides support park prefix (dl:RideName, dca:RideName) for explicit routing
- Mickey ASCII art: 21-line three-circle design, algorithmically generated and
  hand-tuned, perfectly symmetric around column 27 within 56-char header border
- Route map visualization: generates standalone Leaflet/OpenStreetMap HTML files
  with numbered ride markers, colored walking polylines, popups, and legend.
  Entrance markers use a distinct diamond shape (L.divIcon, not numbered);
  ride markers use numbered L.circleMarker bubbles starting at #1.
  RIDE_GPS contains GPS coords for all 44 rides. Maps saved to data/ directory.

### Suggested Future Tasks
- Historical wait time tracking: periodic data collection + trend analysis
- Wait time alerts: notify when a specific ride drops below a threshold
- Multi-day trip planner: optimize across multiple park days
- Weather integration: factor weather conditions into crowd predictions
- Mobile-friendly output: format itinerary for SMS/messaging