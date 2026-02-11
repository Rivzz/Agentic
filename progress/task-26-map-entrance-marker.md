#### Task 26: Fix route map entrance marker (non-numbered diamond)
- Changed entrance markers from L.circleMarker to L.marker with L.divIcon rendering a 45-degree rotated diamond shape
- Entrance markers in both generate_route_map() and generate_multi_route_map() now include "type": "entrance" flag
- _build_leaflet_html() checks marker type: entrance markers use L.divIcon diamond, ride markers use L.circleMarker bubbles
- Legend entries also differentiated: entrance gets rotated diamond icon, rides get circular dot
- Ride stop numbering confirmed still starts at #1 (entrance is unnumbered)
- Updated MAP-02 test to account for entrance no longer being a circleMarker
- Added 3 new tests: MAP-13 (entrance uses divIcon), MAP-14 (first ride is stop #1), MAP-15 (multi-park entrance uses divIcon)
- All 150 tests passing (147 existing + 3 new)
- Mirrored all changes to init.sh embedded Python source
