#### Task 21: Prioritize must-rides at top of route
- Refactored calculate_route() into two-phase algorithm with _greedy_schedule() helper
- Phase 1: schedule must-rides first; Phase 2: fill remaining time with non-must-rides
- Removed 0.3x score multiplier; substituted rides get must_ride=True for priority
- Added 6 new unit tests (MR-PRI-01, MR-PRI-02); 105 tests on main