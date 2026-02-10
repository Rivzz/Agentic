#### Task 24: Cross-park trip planning between Disneyland and DCA
- Added plan-route-multi command for multi-park day planning (CLI + interactive)
- New functions: plan_route_multi(), format_multi_itinerary(), validate_multi_plan_inputs()
- Helper functions: _normalize_park(), _parse_must_rides_multi() for park-prefixed must-rides
- CROSS_PARK_WALK_TIME constant = 10 minutes (DL to DCA esplanade walk)
- Auto-split allocates per-park hours proportional to must-ride count
- Manual split via --split flag with validation against available time
- Must-rides support park prefixes (dl:Space Mountain, dca:Radiator Springs)
- Unprefixed must-rides auto-resolved to their park via static ride data lookup
- Combined itinerary shows park-hop transition row between parks
- Interactive mode (option 8) with inline validation for parks, time, split, must-rides
- CLI mode with --parks, --arrive, --hours, --split, --must-rides, --validate flags
- Added 29 new unit tests (CP-01 through CP-08): basic route, must-rides, auto-split,
  manual split, validate inputs, walk time accounting, format output, parse helpers
- All 135 tests passing (106 existing + 29 new)
- Mirrored all changes to init.sh embedded Python source
- Menu renumbered: plan-route-multi is option 8, save is option 9
