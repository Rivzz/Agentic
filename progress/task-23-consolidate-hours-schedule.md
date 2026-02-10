#### Task 23: Consolidate hours and schedule commands
- Removed fetch_park_hours() and format_park_hours() functions from disney_cli.py
- Added _extract_park_hours_from_schedule() helper that converts filtered schedule
  entries into the park_hours dict format used by format_itinerary()
- Updated plan_route() to derive park_hours from fetch_schedule() +
  filter_schedule_by_date() + _extract_park_hours_from_schedule() instead of
  calling the removed fetch_park_hours()
- Removed 'hours' as separate interactive menu option (was #7), renumbered:
  plan-route is now #7, save is now #8 (8 options total, down from 9)
- Removed 'hours' CLI handler from main() and from save_data() dispatch
- Updated module docstring: 'hours' no longer listed, schedule description
  notes it serves as park hours when no date is given
- Updated format_schedule_for_date() description in menu: "Park schedule / hours"
- Updated error messages to show correct available commands (no 'hours')
- Rewrote 9 unit tests: EC-29/30/31 now test _extract_park_hours_from_schedule(),
  EC-32/33/34 now test format_schedule_for_date(), EC-37 tests DCA schedule
- Updated 7 interactive validation tests (IV-01 through IV-06) to mock
  fetch_schedule instead of fetch_park_hours, and use menu option "7" for
  plan-route instead of "8"
- Mirrored all changes to init.sh embedded Python source
- CLI reduced from ~1459 to ~1392 lines (67 lines of redundancy removed)
- All 100 tests passing