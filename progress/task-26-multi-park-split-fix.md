#### Task 26: Fix multi-park auto-split bias and must-ride warnings
- Replaced count-based auto-split with time-estimation-based auto-split in plan_route_multi()
- New algorithm estimates per-must-ride time: walk_time (from zone data) + 30m wait estimate + ride duration (from static PARK_RIDES data)
- Parks without must-rides get a baseline equal to the smallest must-ride park estimate
- No-must-ride case still produces equal split (unchanged behavior)
- Ported missing-must-ride warning from plan_route() into plan_route_multi() per-park loop
- Warning includes park name, wait time, and total time needed for each must-ride that could not fit
- Added 8 new unit tests: CP-09 (4 tests for time-based split), CP-10 (4 tests for must-ride warnings)
- All 155 tests passing (147 existing + 8 new)
- Synced both fixes to .claude/scripts/init.sh embedded CLI source
