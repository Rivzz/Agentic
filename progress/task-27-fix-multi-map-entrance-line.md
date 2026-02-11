#### Task 27: Fix multi-park route map missing entrance-to-first-ride line
- Bug: generate_multi_route_map() never initialized prev_coord to the first park's entrance GPS, so the polyline from entrance to first ride was skipped
- Root cause: prev_coord started as None; the first ride's "if prev_coord:" check was False, so no line was drawn
- Compare with single-park: generate_route_map() inserts entrance at index 0 of coords_list, so all consecutive polylines include entrance-to-first-ride
- Fix: after entrance marker loop, initialize prev_coord to first park's entrance GPS from PARK_ENTRANCE_GPS
- Added MAP-16 test verifying the entrance-to-first-ride polyline exists in multi-park HTML output
- All 159 tests passing (151 existing + 1 new = 152... actually 159 total per pytest)
- Mirrored fix to init.sh embedded Python source
