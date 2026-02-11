#### Task 26: Route map file auto-cleanup
- Added _cleanup_route_maps(output_dir, max_keep=2) helper function
- Lists route_map_*.html files in output_dir, sorts by mtime, removes oldest when 3+ exist
- Called in generate_route_map() and generate_multi_route_map() before writing new file
- Wrapped in try/except OSError so cleanup failures never break map generation
- Added 4 new unit tests (MAP-13 through MAP-16): threshold behavior, oldest removal, integrated single-park, integrated multi-park
- All 151 tests passing (147 existing + 4 new)
- Mirrored all changes to init.sh embedded Python source
