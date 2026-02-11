#!/usr/bin/env bash
# init.sh - Disneyland Data Acquisition Interface Initializer
# Creates an executable CLI that lets users perform data acquisition tasks
# (wait times, ride closures, schedules, route planning, etc.) against
# Disneyland Resort APIs.
#
# APIs used (no auth required):
#   Queue-Times.com  - Disneyland=16, DCA=17
#   ThemeParks.wiki   - Disneyland=7340550b-..., DCA=832fcd51-...
#
# Python standard library only -- no pip dependencies.

set -euo pipefail

PROJECT_ROOT="C:/Users/mtjan/Documents/Github/Agentic"

##############################################################################
# 1. Ensure required directories exist
##############################################################################
mkdir -p "${PROJECT_ROOT}/data/raw"
mkdir -p "${PROJECT_ROOT}/src"

##############################################################################
# 2. Generate the CLI executable (src/disney_cli.py)
#    This is the main user-facing interface for data acquisition tasks.
##############################################################################
cat > "${PROJECT_ROOT}/src/disney_cli.py" << 'PYTHON_EOF'
#!/usr/bin/env python3
"""
disney_cli.py - Disneyland Data Acquisition CLI

Interactive and command-line interface for fetching wait times,
ride closures, schedules, live data, and planning optimal routes
for Disneyland Resort parks.

Data sources (free, no auth):
  - Queue-Times.com   (wait times)
  - ThemeParks.wiki    (schedules, live status, entity lists)

Usage:
  python disney_cli.py                  # interactive menu
  python disney_cli.py waits [park]     # fetch wait times
  python disney_cli.py schedule [park] [date]  # park schedule / hours (date optional)
  python disney_cli.py live [park]      # fetch live ride/show data
  python disney_cli.py children [park]  # list all child entities
  python disney_cli.py closures [park]  # show currently closed rides
  python disney_cli.py crowd-level [park] # current crowd level (1-10)
  python disney_cli.py plan-route [flags] # optimal ride route planner
  python disney_cli.py plan-route-multi [flags] # cross-park multi-park day planner
  python disney_cli.py save [park] [type] # fetch and save to data/raw/

Schedule date filter (also serves as park hours):
  No date argument defaults to today's schedule (equivalent to old 'hours' command).
  Accepts: MM/DD/YY, MM/DD/YYYY, 'today', 'tomorrow', 'yesterday',
           or a day name ('Monday' through 'Sunday' = next occurrence).

Plan-route flags:
  --park disneyland|dca   Park to plan for (default: disneyland)
  --arrive HH:MM          Arrival time (default: 09:00)
  --hours N               Hours at the park (default: 8)
  --must-rides "R1,R2"    Comma-separated must-ride list (optional)
  --validate              Check inputs without calling APIs

Plan-route-multi flags (cross-park day):
  --parks dl,dca          Parks to visit in order (default: disneyland,dca)
  --arrive HH:MM          Arrival time at first park (default: 09:00)
  --hours N               Total hours across both parks (default: 10)
  --split N,N             Hours per park (default: auto-split based on must-rides)
  --must-rides "dl:R1,dca:R2"  Park-prefixed must-rides (optional)
  --validate              Check inputs without calling APIs

Parks: disneyland | dl | dca
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
QUEUE_TIMES_IDS = {"disneyland": 16, "dl": 16, "dca": 17}
THEMEPARKS_IDS = {
    "disneyland": "7340550b-c14d-4def-80bb-acdb51d49a66",
    "dl": "7340550b-c14d-4def-80bb-acdb51d49a66",
    "dca": "832fcd51-ea19-4e77-85c7-75d5843b127c",
}
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")

# ---------------------------------------------------------------------------
# Route planner — static park data
# ---------------------------------------------------------------------------
# Zone walking times in minutes (symmetric; looked up in both directions)
PARK_ZONES = {
    "disneyland": {
        ("main_street", "adventureland"): 3,
        ("main_street", "new_orleans"): 5,
        ("main_street", "critter_country"): 7,
        ("main_street", "galaxys_edge"): 8,
        ("main_street", "frontierland"): 5,
        ("main_street", "fantasyland"): 4,
        ("main_street", "toontown"): 7,
        ("main_street", "tomorrowland"): 3,
        ("adventureland", "new_orleans"): 3,
        ("adventureland", "critter_country"): 5,
        ("adventureland", "galaxys_edge"): 6,
        ("adventureland", "frontierland"): 4,
        ("adventureland", "fantasyland"): 5,
        ("adventureland", "toontown"): 8,
        ("adventureland", "tomorrowland"): 5,
        ("new_orleans", "critter_country"): 3,
        ("new_orleans", "galaxys_edge"): 4,
        ("new_orleans", "frontierland"): 3,
        ("new_orleans", "fantasyland"): 5,
        ("new_orleans", "toontown"): 8,
        ("new_orleans", "tomorrowland"): 7,
        ("critter_country", "galaxys_edge"): 2,
        ("critter_country", "frontierland"): 4,
        ("critter_country", "fantasyland"): 6,
        ("critter_country", "toontown"): 9,
        ("critter_country", "tomorrowland"): 8,
        ("galaxys_edge", "frontierland"): 3,
        ("galaxys_edge", "fantasyland"): 5,
        ("galaxys_edge", "toontown"): 8,
        ("galaxys_edge", "tomorrowland"): 9,
        ("frontierland", "fantasyland"): 3,
        ("frontierland", "toontown"): 6,
        ("frontierland", "tomorrowland"): 6,
        ("fantasyland", "toontown"): 3,
        ("fantasyland", "tomorrowland"): 4,
        ("toontown", "tomorrowland"): 5,
    },
    "dca": {
        ("buena_vista_street", "hollywood_land"): 3,
        ("buena_vista_street", "avengers_campus"): 5,
        ("buena_vista_street", "cars_land"): 8,
        ("buena_vista_street", "pacific_wharf"): 6,
        ("buena_vista_street", "paradise_gardens"): 5,
        ("buena_vista_street", "pixar_pier"): 7,
        ("buena_vista_street", "grizzly_peak"): 4,
        ("hollywood_land", "avengers_campus"): 3,
        ("hollywood_land", "cars_land"): 7,
        ("hollywood_land", "pacific_wharf"): 5,
        ("hollywood_land", "paradise_gardens"): 5,
        ("hollywood_land", "pixar_pier"): 6,
        ("hollywood_land", "grizzly_peak"): 4,
        ("avengers_campus", "cars_land"): 5,
        ("avengers_campus", "pacific_wharf"): 4,
        ("avengers_campus", "paradise_gardens"): 5,
        ("avengers_campus", "pixar_pier"): 6,
        ("avengers_campus", "grizzly_peak"): 5,
        ("cars_land", "pacific_wharf"): 3,
        ("cars_land", "paradise_gardens"): 5,
        ("cars_land", "pixar_pier"): 6,
        ("cars_land", "grizzly_peak"): 5,
        ("pacific_wharf", "paradise_gardens"): 3,
        ("pacific_wharf", "pixar_pier"): 4,
        ("pacific_wharf", "grizzly_peak"): 3,
        ("paradise_gardens", "pixar_pier"): 3,
        ("paradise_gardens", "grizzly_peak"): 4,
        ("pixar_pier", "grizzly_peak"): 5,
    },
}

# Ride metadata: zone, duration (minutes on ride), tier (big/small)
PARK_RIDES = {
    "disneyland": {
        "Space Mountain": {"zone": "tomorrowland", "duration": 5, "tier": "big"},
        "Matterhorn Bobsleds": {"zone": "fantasyland", "duration": 4, "tier": "big"},
        "Indiana Jones Adventure": {"zone": "adventureland", "duration": 4, "tier": "big"},
        "Pirates of the Caribbean": {"zone": "new_orleans", "duration": 15, "tier": "big"},
        "Haunted Mansion": {"zone": "new_orleans", "duration": 9, "tier": "big"},
        "Tiana's Bayou Adventure": {"zone": "critter_country", "duration": 11, "tier": "big"},
        "Big Thunder Mountain Railroad": {"zone": "frontierland", "duration": 4, "tier": "big"},
        "Star Wars: Rise of the Resistance": {"zone": "galaxys_edge", "duration": 18, "tier": "big"},
        "Millennium Falcon: Smugglers Run": {"zone": "galaxys_edge", "duration": 5, "tier": "big"},
        "It's a Small World": {"zone": "fantasyland", "duration": 15, "tier": "small"},
        "Peter Pan's Flight": {"zone": "fantasyland", "duration": 3, "tier": "small"},
        "Mr. Toad's Wild Ride": {"zone": "fantasyland", "duration": 2, "tier": "small"},
        "Alice in Wonderland": {"zone": "fantasyland", "duration": 4, "tier": "small"},
        "Buzz Lightyear Astro Blasters": {"zone": "tomorrowland", "duration": 5, "tier": "small"},
        "Astro Orbitor": {"zone": "tomorrowland", "duration": 2, "tier": "small"},
        "Autopia": {"zone": "tomorrowland", "duration": 5, "tier": "small"},
        "Finding Nemo Submarine Voyage": {"zone": "tomorrowland", "duration": 14, "tier": "small"},
        "Jungle Cruise": {"zone": "adventureland", "duration": 8, "tier": "small"},
        "Gadget's Go Coaster": {"zone": "toontown", "duration": 1, "tier": "small"},
        "Roger Rabbit's Car Toon Spin": {"zone": "toontown", "duration": 4, "tier": "small"},
        "Snow White's Enchanted Wish": {"zone": "fantasyland", "duration": 3, "tier": "small"},
        "Pinocchio's Daring Journey": {"zone": "fantasyland", "duration": 3, "tier": "small"},
        "Dumbo the Flying Elephant": {"zone": "fantasyland", "duration": 2, "tier": "small"},
        "Mad Tea Party": {"zone": "fantasyland", "duration": 2, "tier": "small"},
        "Casey Jr. Circus Train": {"zone": "fantasyland", "duration": 4, "tier": "small"},
        "Star Tours - The Adventures Continue": {"zone": "tomorrowland", "duration": 5, "tier": "small"},
        "Mickey & Minnie's Runaway Railway": {"zone": "toontown", "duration": 5, "tier": "big"},
    },
    "dca": {
        "Guardians of the Galaxy - Mission: BREAKOUT!": {"zone": "avengers_campus", "duration": 3, "tier": "big"},
        "WEB SLINGERS: A Spider-Man Adventure": {"zone": "avengers_campus", "duration": 5, "tier": "big"},
        "Radiator Springs Racers": {"zone": "cars_land", "duration": 5, "tier": "big"},
        "Incredicoaster": {"zone": "pixar_pier", "duration": 3, "tier": "big"},
        "Grizzly River Run": {"zone": "grizzly_peak", "duration": 7, "tier": "big"},
        "Soarin' Around the World": {"zone": "grizzly_peak", "duration": 5, "tier": "big"},
        "Monsters, Inc. Mike & Sulley to the Rescue!": {"zone": "hollywood_land", "duration": 5, "tier": "small"},
        "Mater's Junkyard Jamboree": {"zone": "cars_land", "duration": 2, "tier": "small"},
        "Luigi's Rollickin' Roadsters": {"zone": "cars_land", "duration": 2, "tier": "small"},
        "Toy Story Midway Mania!": {"zone": "pixar_pier", "duration": 6, "tier": "small"},
        "Inside Out Emotional Whirlwind": {"zone": "pixar_pier", "duration": 2, "tier": "small"},
        "Goofy's Sky School": {"zone": "paradise_gardens", "duration": 2, "tier": "small"},
        "Silly Symphony Swings": {"zone": "paradise_gardens", "duration": 3, "tier": "small"},
        "Golden Zephyr": {"zone": "paradise_gardens", "duration": 3, "tier": "small"},
        "Jumpin' Jellyfish": {"zone": "pixar_pier", "duration": 2, "tier": "small"},
        "The Little Mermaid - Ariel's Undersea Adventure": {"zone": "paradise_gardens", "duration": 6, "tier": "small"},
        "Pixar Pal-A-Round": {"zone": "pixar_pier", "duration": 8, "tier": "small"},
    },
}

PARK_ENTRANCE = {"disneyland": "main_street", "dl": "main_street", "dca": "buena_vista_street"}

# GPS coordinates for ride locations (lat, lng) — used for map visualization
RIDE_GPS = {
    "disneyland": {
        "Space Mountain": (33.8113, -117.9176),
        "Matterhorn Bobsleds": (33.8128, -117.9183),
        "Indiana Jones Adventure": (33.8114, -117.9209),
        "Pirates of the Caribbean": (33.8113, -117.9210),
        "Haunted Mansion": (33.8118, -117.9215),
        "Tiana's Bayou Adventure": (33.8121, -117.9225),
        "Big Thunder Mountain Railroad": (33.8127, -117.9221),
        "Star Wars: Rise of the Resistance": (33.8137, -117.9224),
        "Millennium Falcon: Smugglers Run": (33.8134, -117.9229),
        "It's a Small World": (33.8141, -117.9183),
        "Peter Pan's Flight": (33.8133, -117.9189),
        "Mr. Toad's Wild Ride": (33.8132, -117.9193),
        "Alice in Wonderland": (33.8131, -117.9186),
        "Buzz Lightyear Astro Blasters": (33.8117, -117.9172),
        "Astro Orbitor": (33.8112, -117.9168),
        "Autopia": (33.8122, -117.9163),
        "Finding Nemo Submarine Voyage": (33.8127, -117.9170),
        "Jungle Cruise": (33.8109, -117.9198),
        "Gadget's Go Coaster": (33.8148, -117.9185),
        "Roger Rabbit's Car Toon Spin": (33.8147, -117.9180),
        "Snow White's Enchanted Wish": (33.8131, -117.9195),
        "Pinocchio's Daring Journey": (33.8132, -117.9197),
        "Dumbo the Flying Elephant": (33.8136, -117.9191),
        "Mad Tea Party": (33.8130, -117.9182),
        "Casey Jr. Circus Train": (33.8136, -117.9179),
        "Star Tours - The Adventures Continue": (33.8118, -117.9166),
        "Mickey & Minnie's Runaway Railway": (33.8145, -117.9177),
    },
    "dca": {
        "Guardians of the Galaxy - Mission: BREAKOUT!": (33.8068, -117.9174),
        "WEB SLINGERS: A Spider-Man Adventure": (33.8062, -117.9181),
        "Radiator Springs Racers": (33.8055, -117.9197),
        "Incredicoaster": (33.8045, -117.9215),
        "Grizzly River Run": (33.8074, -117.9201),
        "Soarin' Around the World": (33.8082, -117.9199),
        "Monsters, Inc. Mike & Sulley to the Rescue!": (33.8076, -117.9181),
        "Mater's Junkyard Jamboree": (33.8050, -117.9193),
        "Luigi's Rollickin' Roadsters": (33.8052, -117.9190),
        "Toy Story Midway Mania!": (33.8046, -117.9208),
        "Inside Out Emotional Whirlwind": (33.8043, -117.9213),
        "Goofy's Sky School": (33.8062, -117.9214),
        "Silly Symphony Swings": (33.8060, -117.9210),
        "Golden Zephyr": (33.8057, -117.9213),
        "Jumpin' Jellyfish": (33.8048, -117.9217),
        "The Little Mermaid - Ariel's Undersea Adventure": (33.8063, -117.9218),
        "Pixar Pal-A-Round": (33.8042, -117.9211),
    },
}

# Park entrance GPS coordinates for map centering and route start
PARK_ENTRANCE_GPS = {
    "disneyland": (33.8104, -117.9190),
    "dca": (33.8085, -117.9187),
}

# ---------------------------------------------------------------------------
# Walkway graph for road-based pathfinding on route maps
# ---------------------------------------------------------------------------
# Each park has a dict of named waypoint nodes with GPS coords, plus an
# adjacency list (edges). Rides map to their nearest walkway node so A*
# can find a path that follows actual park roads instead of cutting through
# buildings, fountains, or landscaping.
#
# Node naming convention: "{zone_abbreviation}_{landmark}" e.g. "ms_hub"
# means Main Street hub intersection.

WALKWAY_NODES = {
    "disneyland": {
        # -- Main Street --
        "entrance":         (33.8104, -117.9190),
        "ms_mid":           (33.8108, -117.9190),
        "ms_hub":           (33.8116, -117.9190),
        # -- Hub spokes --
        "hub_west":         (33.8116, -117.9197),
        "hub_east":         (33.8116, -117.9182),
        "hub_north":        (33.8120, -117.9190),
        # -- Adventureland --
        "adv_entrance":     (33.8113, -117.9197),
        "adv_junction":     (33.8110, -117.9202),
        "adv_jungle":       (33.8109, -117.9198),
        "adv_indy":         (33.8114, -117.9209),
        # -- New Orleans Square --
        "nos_entrance":     (33.8114, -117.9208),
        "nos_pirates":      (33.8113, -117.9210),
        "nos_mansion":      (33.8118, -117.9215),
        "nos_bend":         (33.8116, -117.9218),
        # -- Critter Country --
        "cc_entrance":      (33.8119, -117.9220),
        "cc_tianas":        (33.8121, -117.9225),
        # -- Frontierland --
        "fl_entrance":      (33.8120, -117.9197),
        "fl_path":          (33.8123, -117.9203),
        "fl_thunder":       (33.8127, -117.9221),
        "fl_bend":          (33.8125, -117.9212),
        # -- Galaxy's Edge --
        "ge_entrance":      (33.8130, -117.9225),
        "ge_path":          (33.8133, -117.9227),
        "ge_falcon":        (33.8134, -117.9229),
        "ge_rise":          (33.8137, -117.9224),
        # -- Fantasyland --
        "fan_entrance":     (33.8122, -117.9190),
        "fan_castle":       (33.8124, -117.9190),
        "fan_west":         (33.8128, -117.9196),
        "fan_center":       (33.8130, -117.9190),
        "fan_east":         (33.8128, -117.9183),
        "fan_north":        (33.8135, -117.9190),
        "fan_nw":           (33.8134, -117.9196),
        "fan_alice_area":   (33.8131, -117.9186),
        "fan_teacups":      (33.8130, -117.9182),
        "fan_storybook":    (33.8136, -117.9179),
        "fan_small_world":  (33.8141, -117.9183),
        "fan_dumbo":        (33.8136, -117.9191),
        # -- Toontown --
        "tt_entrance":      (33.8143, -117.9183),
        "tt_main":          (33.8145, -117.9180),
        "tt_gadget":        (33.8148, -117.9185),
        "tt_roger":         (33.8147, -117.9180),
        "tt_mickey_rail":   (33.8145, -117.9177),
        # -- Tomorrowland --
        "tom_entrance":     (33.8116, -117.9178),
        "tom_path":         (33.8115, -117.9174),
        "tom_astro":        (33.8112, -117.9168),
        "tom_buzz":         (33.8117, -117.9172),
        "tom_space":        (33.8113, -117.9176),
        "tom_star_tours":   (33.8118, -117.9166),
        "tom_autopia":      (33.8122, -117.9163),
        "tom_nemo":         (33.8127, -117.9170),
        "tom_north":        (33.8124, -117.9174),
        "tom_matterhorn":   (33.8128, -117.9179),
    },
    "dca": {
        # -- Buena Vista Street --
        "entrance":         (33.8085, -117.9187),
        "bvs_mid":          (33.8081, -117.9188),
        "bvs_plaza":        (33.8077, -117.9189),
        # -- Hollywood Land --
        "hl_entrance":      (33.8076, -117.9183),
        "hl_monsters":      (33.8076, -117.9181),
        # -- Avengers Campus --
        "ac_entrance":      (33.8070, -117.9179),
        "ac_guardians":     (33.8068, -117.9174),
        "ac_webslingers":   (33.8062, -117.9181),
        "ac_path":          (33.8065, -117.9178),
        # -- Main crossroads / Pacific Wharf area --
        "pw_junction":      (33.8074, -117.9193),
        "pw_path":          (33.8072, -117.9197),
        "pw_south":         (33.8068, -117.9200),
        # -- Grizzly Peak --
        "gp_entrance":      (33.8076, -117.9198),
        "gp_soarin":        (33.8082, -117.9199),
        "gp_river":         (33.8074, -117.9201),
        # -- Cars Land --
        "cl_entrance":      (33.8062, -117.9195),
        "cl_main":          (33.8058, -117.9194),
        "cl_radiator":      (33.8055, -117.9197),
        "cl_mater":         (33.8050, -117.9193),
        "cl_luigi":         (33.8052, -117.9190),
        # -- Paradise Gardens / Pixar Pier --
        "pg_entrance":      (33.8066, -117.9208),
        "pg_path":          (33.8063, -117.9212),
        "pg_goofys":        (33.8062, -117.9214),
        "pg_mermaid":       (33.8063, -117.9218),
        "pg_silly":         (33.8060, -117.9210),
        "pp_entrance":      (33.8050, -117.9212),
        "pp_incredi":       (33.8045, -117.9215),
        "pp_toystory":      (33.8046, -117.9208),
        "pp_inside_out":    (33.8043, -117.9213),
        "pp_jellyfish":     (33.8048, -117.9217),
        "pp_pal_a_round":   (33.8042, -117.9211),
        "pp_golden":        (33.8057, -117.9213),
    },
}

WALKWAY_EDGES = {
    "disneyland": [
        # Main Street corridor
        ("entrance", "ms_mid"),
        ("ms_mid", "ms_hub"),
        # Hub connections (central plaza)
        ("ms_hub", "hub_west"),
        ("ms_hub", "hub_east"),
        ("ms_hub", "hub_north"),
        ("hub_west", "hub_north"),
        ("hub_east", "hub_north"),
        # Hub to Adventureland
        ("hub_west", "adv_entrance"),
        ("adv_entrance", "adv_junction"),
        ("adv_junction", "adv_jungle"),
        ("adv_junction", "adv_indy"),
        # Adventureland to New Orleans Square
        ("adv_indy", "nos_entrance"),
        ("nos_entrance", "nos_pirates"),
        ("nos_pirates", "nos_mansion"),
        ("nos_entrance", "nos_bend"),
        ("nos_bend", "nos_mansion"),
        # New Orleans to Critter Country
        ("nos_mansion", "cc_entrance"),
        ("nos_bend", "cc_entrance"),
        ("cc_entrance", "cc_tianas"),
        # Hub to Frontierland
        ("hub_west", "fl_entrance"),
        ("hub_north", "fl_entrance"),
        ("fl_entrance", "fl_path"),
        ("fl_path", "fl_bend"),
        ("fl_bend", "fl_thunder"),
        # Frontierland to Galaxy's Edge
        ("fl_thunder", "ge_entrance"),
        ("ge_entrance", "ge_path"),
        ("ge_path", "ge_falcon"),
        ("ge_path", "ge_rise"),
        # Critter Country to Galaxy's Edge (back path)
        ("cc_tianas", "ge_entrance"),
        # Hub to Fantasyland (through castle)
        ("hub_north", "fan_entrance"),
        ("fan_entrance", "fan_castle"),
        ("fan_castle", "fan_center"),
        ("fan_castle", "fan_west"),
        ("fan_castle", "fan_east"),
        # Fantasyland internal paths
        ("fan_west", "fan_center"),
        ("fan_west", "fan_nw"),
        ("fan_center", "fan_east"),
        ("fan_center", "fan_north"),
        ("fan_center", "fan_dumbo"),
        ("fan_east", "fan_alice_area"),
        ("fan_east", "fan_teacups"),
        ("fan_alice_area", "fan_teacups"),
        ("fan_north", "fan_nw"),
        ("fan_north", "fan_dumbo"),
        ("fan_north", "fan_storybook"),
        ("fan_north", "fan_small_world"),
        ("fan_storybook", "fan_small_world"),
        # Fantasyland to Frontierland connection
        ("fan_west", "fl_path"),
        ("fan_nw", "fl_bend"),
        # Fantasyland to Toontown
        ("fan_small_world", "tt_entrance"),
        ("tt_entrance", "tt_main"),
        ("tt_main", "tt_gadget"),
        ("tt_main", "tt_roger"),
        ("tt_main", "tt_mickey_rail"),
        ("tt_gadget", "tt_roger"),
        # Hub to Tomorrowland
        ("hub_east", "tom_entrance"),
        ("tom_entrance", "tom_path"),
        ("tom_path", "tom_astro"),
        ("tom_path", "tom_buzz"),
        ("tom_path", "tom_space"),
        ("tom_buzz", "tom_space"),
        ("tom_buzz", "tom_star_tours"),
        ("tom_star_tours", "tom_autopia"),
        ("tom_autopia", "tom_nemo"),
        ("tom_nemo", "tom_north"),
        ("tom_north", "tom_matterhorn"),
        # Tomorrowland to Fantasyland connection
        ("tom_matterhorn", "fan_east"),
        ("tom_north", "fan_east"),
        # Teacups area to Matterhorn corridor
        ("fan_teacups", "tom_matterhorn"),
        ("fan_storybook", "tt_entrance"),
    ],
    "dca": [
        # Buena Vista Street
        ("entrance", "bvs_mid"),
        ("bvs_mid", "bvs_plaza"),
        # Plaza to Hollywood Land
        ("bvs_plaza", "hl_entrance"),
        ("hl_entrance", "hl_monsters"),
        # Hollywood Land to Avengers Campus
        ("hl_entrance", "ac_entrance"),
        ("ac_entrance", "ac_path"),
        ("ac_path", "ac_guardians"),
        ("ac_path", "ac_webslingers"),
        # Plaza to Pacific Wharf / main crossroads
        ("bvs_plaza", "pw_junction"),
        ("pw_junction", "pw_path"),
        ("pw_path", "pw_south"),
        # Pacific Wharf to Grizzly Peak
        ("pw_junction", "gp_entrance"),
        ("gp_entrance", "gp_soarin"),
        ("gp_entrance", "gp_river"),
        # Pacific Wharf to Cars Land
        ("pw_south", "cl_entrance"),
        ("cl_entrance", "cl_main"),
        ("cl_main", "cl_radiator"),
        ("cl_main", "cl_mater"),
        ("cl_main", "cl_luigi"),
        ("cl_mater", "cl_luigi"),
        # Avengers Campus to Cars Land back path
        ("ac_webslingers", "cl_entrance"),
        # Pacific Wharf to Paradise Gardens
        ("pw_south", "pg_entrance"),
        ("pg_entrance", "pg_path"),
        ("pg_path", "pg_goofys"),
        ("pg_path", "pg_silly"),
        ("pg_goofys", "pg_mermaid"),
        ("pg_goofys", "pp_golden"),
        ("pg_silly", "pp_golden"),
        # Paradise Gardens to Pixar Pier
        ("pp_golden", "pp_entrance"),
        ("pp_entrance", "pp_toystory"),
        ("pp_entrance", "pp_incredi"),
        ("pp_entrance", "pp_jellyfish"),
        ("pp_incredi", "pp_inside_out"),
        ("pp_incredi", "pp_pal_a_round"),
        ("pp_inside_out", "pp_pal_a_round"),
        ("pp_jellyfish", "pp_incredi"),
        # Grizzly Peak to Paradise Gardens connection
        ("gp_river", "pg_entrance"),
        # Mermaid area
        ("pg_mermaid", "pp_jellyfish"),
    ],
}

# Maps each ride name to its nearest walkway node
RIDE_TO_NODE = {
    "disneyland": {
        "Space Mountain": "tom_space",
        "Matterhorn Bobsleds": "tom_matterhorn",
        "Indiana Jones Adventure": "adv_indy",
        "Pirates of the Caribbean": "nos_pirates",
        "Haunted Mansion": "nos_mansion",
        "Tiana's Bayou Adventure": "cc_tianas",
        "Big Thunder Mountain Railroad": "fl_thunder",
        "Star Wars: Rise of the Resistance": "ge_rise",
        "Millennium Falcon: Smugglers Run": "ge_falcon",
        "It's a Small World": "fan_small_world",
        "Peter Pan's Flight": "fan_west",
        "Mr. Toad's Wild Ride": "fan_west",
        "Alice in Wonderland": "fan_alice_area",
        "Buzz Lightyear Astro Blasters": "tom_buzz",
        "Astro Orbitor": "tom_astro",
        "Autopia": "tom_autopia",
        "Finding Nemo Submarine Voyage": "tom_nemo",
        "Jungle Cruise": "adv_jungle",
        "Gadget's Go Coaster": "tt_gadget",
        "Roger Rabbit's Car Toon Spin": "tt_roger",
        "Snow White's Enchanted Wish": "fan_west",
        "Pinocchio's Daring Journey": "fan_west",
        "Dumbo the Flying Elephant": "fan_dumbo",
        "Mad Tea Party": "fan_teacups",
        "Casey Jr. Circus Train": "fan_storybook",
        "Star Tours - The Adventures Continue": "tom_star_tours",
        "Mickey & Minnie's Runaway Railway": "tt_mickey_rail",
    },
    "dca": {
        "Guardians of the Galaxy - Mission: BREAKOUT!": "ac_guardians",
        "WEB SLINGERS: A Spider-Man Adventure": "ac_webslingers",
        "Radiator Springs Racers": "cl_radiator",
        "Incredicoaster": "pp_incredi",
        "Grizzly River Run": "gp_river",
        "Soarin' Around the World": "gp_soarin",
        "Monsters, Inc. Mike & Sulley to the Rescue!": "hl_monsters",
        "Mater's Junkyard Jamboree": "cl_mater",
        "Luigi's Rollickin' Roadsters": "cl_luigi",
        "Toy Story Midway Mania!": "pp_toystory",
        "Inside Out Emotional Whirlwind": "pp_inside_out",
        "Goofy's Sky School": "pg_goofys",
        "Silly Symphony Swings": "pg_silly",
        "Golden Zephyr": "pp_golden",
        "Jumpin' Jellyfish": "pp_jellyfish",
        "The Little Mermaid - Ariel's Undersea Adventure": "pg_mermaid",
        "Pixar Pal-A-Round": "pp_pal_a_round",
    },
}

# Entrance node name (must exist in WALKWAY_NODES)
ENTRANCE_NODE = "entrance"


def _haversine(lat1, lng1, lat2, lng2):
    """Haversine distance in meters between two GPS points."""
    import math
    R = 6371000  # Earth radius in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _build_adjacency(park):
    """Build adjacency dict from WALKWAY_EDGES for the given park."""
    nodes = WALKWAY_NODES.get(park, {})
    edges = WALKWAY_EDGES.get(park, [])
    adj = {n: [] for n in nodes}
    for a, b in edges:
        if a in nodes and b in nodes:
            dist = _haversine(nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1])
            adj[a].append((b, dist))
            adj[b].append((a, dist))
    return adj


def _astar_path(park, start_node, end_node):
    """A* pathfinding on the walkway graph. Returns list of node names or None."""
    import heapq
    nodes = WALKWAY_NODES.get(park, {})
    if start_node not in nodes or end_node not in nodes:
        return None
    if start_node == end_node:
        return [start_node]

    adj = _build_adjacency(park)
    goal_lat, goal_lng = nodes[end_node]

    # Priority queue: (f_score, counter, node)
    counter = 0
    open_set = [(0, counter, start_node)]
    came_from = {}
    g_score = {start_node: 0}

    while open_set:
        _, _, current = heapq.heappop(open_set)
        if current == end_node:
            # Reconstruct path
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            path.reverse()
            return path

        for neighbor, dist in adj.get(current, []):
            tentative_g = g_score[current] + dist
            if tentative_g < g_score.get(neighbor, float("inf")):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                nlat, nlng = nodes[neighbor]
                h = _haversine(nlat, nlng, goal_lat, goal_lng)
                f = tentative_g + h
                counter += 1
                heapq.heappush(open_set, (f, counter, neighbor))

    return None  # No path found


def _get_walk_path(from_ride, to_ride, park):
    """Return list of (lat, lng) coords tracing the walkway between two rides.

    Falls back to a straight line if either ride lacks a node mapping or if
    A* finds no path.
    """
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    ride_nodes = RIDE_TO_NODE.get(park_key, {})
    nodes = WALKWAY_NODES.get(park_key, {})

    start_node = ride_nodes.get(from_ride)
    end_node = ride_nodes.get(to_ride)

    if not start_node or not end_node:
        return None  # Caller will fall back to straight line

    path = _astar_path(park_key, start_node, end_node)
    if not path:
        return None

    return [nodes[n] for n in path]


def _get_walk_path_from_entrance(to_ride, park):
    """Return walkway coords from the park entrance to a ride."""
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    ride_nodes = RIDE_TO_NODE.get(park_key, {})
    nodes = WALKWAY_NODES.get(park_key, {})

    end_node = ride_nodes.get(to_ride)
    if not end_node:
        return None

    path = _astar_path(park_key, ENTRANCE_NODE, end_node)
    if not path:
        return None

    return [nodes[n] for n in path]


# Walking time in minutes between Disneyland and DCA entrances (through esplanade)
CROSS_PARK_WALK_TIME = 10

# Attractions excluded from route planning — carousels, shows, experiences,
# walkthroughs, character meets, transportation, playgrounds, galleries, tours.
# These are returned by the Queue-Times API but are not traditional rides.
EXCLUDED_ATTRACTIONS = {
    # --- Disneyland: Carousels ---
    "King Arthur Carrousel",
    # --- Disneyland: Shows ---
    "Walt Disney's Enchanted Tiki Room",
    "Great Moments with Mr. Lincoln",
    "Main Street Cinema",
    "Opera House - Walt Disney - A Magical Life",
    "Walt Disney - A Magical Life",
    # --- Disneyland: Walkthroughs / Experiences ---
    "Adventureland Treehouse inspired by Walt Disney\u2019s Swiss Family Robinson",
    "Sleeping Beauty Castle Walkthrough",
    "Pirate's Lair on Tom Sawyer Island",
    "The Disney Gallery",
    # --- Disneyland: Character Meets ---
    "Meet Disney Princesses at Royal Hall",
    "Mickey's House and Meet Mickey Mouse",
    "Minnie's House",
    # --- Disneyland: Transportation ---
    "Disneyland Railroad",
    "Disneyland Monorail",
    "Main Street Vehicles",
    # --- Disneyland: Shooting Galleries ---
    "Frontierland Shootin' Exposition",
    # --- Disneyland: Playgrounds ---
    "Donald's Duck Pond",
    "Goofy's How-to-Play Yard",
    # --- Disneyland: Scenic Experiences ---
    "Sailing Ship Columbia",
    "Mark Twain Riverboat",
    "Storybook Land Canal Boats",
    "Davy Crockett's Explorer Canoes",
    # --- DCA: Carousels ---
    "Jessie's Critter Carousel",
    # --- DCA: Shows ---
    "Mickey's PhilharMagic",
    "Turtle Talk with Crush",
    "Animation Academy",
    "World of Color Happiness!",
    "World of Color",
    # --- DCA: Experiences / Walkthroughs ---
    "Sorcerer's Workshop",
    "Redwood Creek Challenge Trail",
    "The Bakery Tour",
    "Games of Pixar Pier",
}

# Suffixes/patterns that indicate non-ride entries from the API
_EXCLUDED_SUFFIXES = ("Single Rider",)

# ---------------------------------------------------------------------------
# Core fetch helper
# ---------------------------------------------------------------------------
def fetch_json(url):
    """Fetch a URL and return parsed JSON."""
    req = urllib.request.Request(url, headers={"User-Agent": "DisneyDataCLI/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status} from {url}")
        return json.loads(resp.read().decode())

# ---------------------------------------------------------------------------
# Data acquisition functions
# ---------------------------------------------------------------------------
def fetch_wait_times(park="disneyland"):
    park_id = QUEUE_TIMES_IDS[park.lower()]
    url = f"https://queue-times.com/parks/{park_id}/queue_times.json"
    data = fetch_json(url)
    if "lands" not in data:
        raise ValueError("Response missing 'lands' key")
    return data

def fetch_schedule(park="disneyland"):
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/schedule"
    data = fetch_json(url)
    if "schedule" not in data:
        raise ValueError("Response missing 'schedule' key")
    return data

def fetch_live(park="disneyland"):
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/live"
    data = fetch_json(url)
    if "liveData" not in data:
        raise ValueError("Response missing 'liveData' key")
    return data

def fetch_children(park="disneyland"):
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/children"
    data = fetch_json(url)
    if "children" not in data:
        raise ValueError("Response missing 'children' key")
    return data

def fetch_closures(park="disneyland"):
    """Fetch live data and filter to closed rides only."""
    data = fetch_live(park)
    closed = [
        {"name": e["name"], "id": e["id"], "entityType": e.get("entityType", "unknown")}
        for e in data.get("liveData", [])
        if e.get("status") == "CLOSED" and e.get("entityType") in ("ATTRACTION", "RIDE")
    ]
    return {"park": park, "timestamp": datetime.now().isoformat(), "closed_rides": closed, "count": len(closed)}

PARK_NAMES = {
    "disneyland": "Disneyland Park",
    "dl": "Disneyland Park",
    "dca": "Disney California Adventure",
}

# Pacific Time offset from UTC (standard: -8, daylight: -7)
# Python stdlib has no timezone database, so we approximate DST:
# DST runs from second Sunday of March to first Sunday of November
def _is_pacific_dst(dt):
    year = dt.year
    # Second Sunday of March
    mar1 = datetime(year, 3, 1)
    march_sun2 = 14 - (mar1.weekday() + 1) % 7  # day of month for 2nd Sunday
    dst_start = datetime(year, 3, march_sun2, 2, 0)
    # First Sunday of November
    nov1 = datetime(year, 11, 1)
    nov_sun1 = 7 - (nov1.weekday() + 1) % 7
    if nov_sun1 == 0:
        nov_sun1 = 7
    dst_end = datetime(year, 11, nov_sun1, 2, 0)
    return dst_start <= dt < dst_end

def _utc_to_pacific(dt_str):
    if not dt_str:
        return None
    dt_str = dt_str.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(dt_str)
    except ValueError:
        return None
    if dt.tzinfo is not None:
        utc_naive = datetime.utcfromtimestamp(dt.timestamp())
    else:
        utc_naive = dt
    offset_hours = -7 if _is_pacific_dst(utc_naive) else -8
    pacific = utc_naive + timedelta(hours=offset_hours)
    return pacific

DAY_NAMES = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

def parse_date_input(text):
    """Parse a human-friendly date string into a date string (YYYY-MM-DD).

    Accepts:
      - None or empty string: returns today's date
      - 'today': returns today's date
      - 'tomorrow': returns tomorrow's date
      - 'yesterday': returns yesterday's date
      - Day names ('Monday' .. 'Sunday'): returns the next occurrence
        of that day from today (if today is that day, returns today)
      - Explicit dates: MM/DD/YY or MM/DD/YYYY

    Returns (date_str, error). On success error is None; on failure date_str is None.
    """
    if not text or not text.strip():
        return datetime.now().strftime("%Y-%m-%d"), None

    cleaned = text.strip().lower()

    # Keywords
    if cleaned == "today":
        return datetime.now().strftime("%Y-%m-%d"), None
    if cleaned == "tomorrow":
        return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"), None
    if cleaned == "yesterday":
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"), None

    # Day names (must be full word, case-insensitive)
    if cleaned in DAY_NAMES:
        target_weekday = DAY_NAMES[cleaned]
        today = datetime.now()
        current_weekday = today.weekday()
        days_ahead = (target_weekday - current_weekday) % 7
        if days_ahead == 0:
            # Same day means today
            target_date = today
        else:
            target_date = today + timedelta(days=days_ahead)
        return target_date.strftime("%Y-%m-%d"), None

    # Explicit date formats: MM/DD/YY or MM/DD/YYYY
    for fmt in ("%m/%d/%y", "%m/%d/%Y"):
        try:
            parsed = datetime.strptime(cleaned, fmt)
            return parsed.strftime("%Y-%m-%d"), None
        except ValueError:
            continue

    return None, (
        f"Could not parse date: '{text.strip()}'. "
        "Accepted formats: MM/DD/YY, MM/DD/YYYY, 'today', 'tomorrow', "
        "'yesterday', or a day name (e.g., 'Thursday')."
    )

def filter_schedule_by_date(schedule_data, target_date):
    """Filter a schedule API response to entries matching target_date (YYYY-MM-DD)."""
    filtered = []
    for entry in schedule_data.get("schedule", []):
        if entry.get("date") == target_date:
            filtered.append(entry)
    return filtered

def format_schedule_for_date(park, target_date, entries):
    """Format filtered schedule entries for display with UTC-to-Pacific conversion."""
    park_name = PARK_NAMES.get(park.lower(), park)
    lines = []
    lines.append("")
    lines.append(f"  {park_name}")
    lines.append(f"  Schedule for {target_date}")
    lines.append("  " + "-" * 40)

    if not entries:
        lines.append("  No schedule data available for this date")
        lines.append("")
        return "\n".join(lines)

    operating = [e for e in entries if e.get("type") == "OPERATING"]
    extras = [e for e in entries if e.get("type") != "OPERATING"]

    if not operating:
        lines.append("  Park is CLOSED on this date")
    else:
        for op in operating:
            open_pt = _utc_to_pacific(op.get("openingTime", ""))
            close_pt = _utc_to_pacific(op.get("closingTime", ""))
            open_str = open_pt.strftime("%I:%M %p") if open_pt else "N/A"
            close_str = close_pt.strftime("%I:%M %p") if close_pt else "N/A"
            lines.append(f"  Open:  {open_str}")
            lines.append(f"  Close: {close_str}")
            if open_pt and close_pt:
                diff = (close_pt - open_pt).total_seconds() / 3600
                if diff < 0:
                    diff += 24
                h = int(diff)
                m = int((diff - h) * 60)
                lines.append(f"  Total: {h}h {m:02d}m")

    for ex in extras:
        label = ex.get("type", "UNKNOWN").replace("_", " ").title()
        open_pt = _utc_to_pacific(ex.get("openingTime", ""))
        close_pt = _utc_to_pacific(ex.get("closingTime", ""))
        open_str = open_pt.strftime("%I:%M %p") if open_pt else "N/A"
        close_str = close_pt.strftime("%I:%M %p") if close_pt else "N/A"
        lines.append(f"  {label}: {open_str} - {close_str}")

    lines.append("")
    return "\n".join(lines)

def _extract_park_hours_from_schedule(schedule_entries, park="disneyland"):
    """Convert filtered schedule entries into the park_hours dict format
    used by format_itinerary(). This replaces the old fetch_park_hours()
    and format_park_hours() functions."""
    operating = [e for e in schedule_entries if e.get("type") == "OPERATING"]
    extras = [e for e in schedule_entries if e.get("type") != "OPERATING"]

    result = {
        "is_open_today": len(operating) > 0,
        "operating_hours": [],
        "extra_hours": [],
    }

    for op in operating:
        open_pt = _utc_to_pacific(op.get("openingTime", ""))
        close_pt = _utc_to_pacific(op.get("closingTime", ""))
        hours_info = {
            "opening_time": open_pt.strftime("%I:%M %p") if open_pt else None,
            "closing_time": close_pt.strftime("%I:%M %p") if close_pt else None,
        }
        if open_pt and close_pt:
            diff = (close_pt - open_pt).total_seconds() / 3600
            if diff < 0:
                diff += 24
            hours_info["total_hours"] = round(diff, 1)
        result["operating_hours"].append(hours_info)

    for ex in extras:
        open_pt = _utc_to_pacific(ex.get("openingTime", ""))
        close_pt = _utc_to_pacific(ex.get("closingTime", ""))
        result["extra_hours"].append({
            "type": ex.get("type", "UNKNOWN"),
            "opening_time": open_pt.strftime("%I:%M %p") if open_pt else None,
            "closing_time": close_pt.strftime("%I:%M %p") if close_pt else None,
        })

    return result

def calculate_crowd_level(avg_wait):
    """Calculate crowd level on a 1-10 scale from average wait time.

    Formula: round(1 + 9 * (avg_wait - 5) / (75 - 5)), clamped to [1, 10].
    - avg_wait <= 5 minutes  -> level 1 (empty)
    - avg_wait ~40 minutes   -> level 6 (moderate)
    - avg_wait >= 75 minutes -> level 10 (packed)
    """
    raw = 1 + 9 * (avg_wait - 5) / (75 - 5)
    return max(1, min(10, round(raw)))

def fetch_crowd_level(park="disneyland"):
    """Fetch current wait times, compute average, and return crowd level with breakdown."""
    data = fetch_wait_times(park)
    all_waits = []
    ride_details = []
    for land in data.get("lands", []):
        for ride in land.get("rides", []):
            if ride.get("is_open"):
                wait = ride.get("wait_time", 0)
                all_waits.append(wait)
                ride_details.append({"name": ride["name"], "wait_time": wait, "land": land["name"]})

    if not all_waits:
        return {
            "park": park,
            "timestamp": datetime.now().isoformat(),
            "crowd_level": 1,
            "avg_wait": 0,
            "open_rides": 0,
            "max_wait": 0,
            "max_wait_ride": "N/A",
            "label": "Empty (no open rides reporting waits)",
            "rides": [],
        }

    avg_wait = sum(all_waits) / len(all_waits)
    level = calculate_crowd_level(avg_wait)
    max_wait = max(all_waits)
    max_ride = next((r["name"] for r in ride_details if r["wait_time"] == max_wait), "Unknown")

    labels = {
        1: "Ghost Town",
        2: "Very Light",
        3: "Light",
        4: "Below Average",
        5: "Moderate",
        6: "Above Average",
        7: "Busy",
        8: "Very Busy",
        9: "Packed",
        10: "Insane",
    }

    # Sort rides by wait time descending for the breakdown
    ride_details.sort(key=lambda r: r["wait_time"], reverse=True)

    return {
        "park": park,
        "timestamp": datetime.now().isoformat(),
        "crowd_level": level,
        "label": labels.get(level, "Unknown"),
        "avg_wait": round(avg_wait, 1),
        "open_rides": len(all_waits),
        "max_wait": max_wait,
        "max_wait_ride": max_ride,
        "rides": ride_details,
    }

# ---------------------------------------------------------------------------
# Route planner — functions
# ---------------------------------------------------------------------------
def _normalize_ride_name(name):
    """Lowercase, strip punctuation for fuzzy matching."""
    return (
        name.lower().strip()
        .replace("\u2019", "").replace("'", "").replace('"', "")
        .replace(":", "").replace("-", " ").replace("  ", " ")
    )

def _match_ride_name(api_name, park_rides):
    """Match an API ride name to a known ride in our static data."""
    if api_name in park_rides:
        return api_name
    norm = _normalize_ride_name(api_name)
    for known in park_rides:
        if _normalize_ride_name(known) == norm:
            return known
    for known in park_rides:
        kn = _normalize_ride_name(known)
        if kn in norm or norm in kn:
            return known
    return None

def _zone_walk_time(park, zone_a, zone_b):
    """Get walking time in minutes between two zones in a park."""
    if zone_a == zone_b:
        return 2
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    zones = PARK_ZONES.get(park_key, {})
    return zones.get((zone_a, zone_b), zones.get((zone_b, zone_a), 8))

def fetch_live_ride_data(park="disneyland"):
    """Fetch and merge ride data from Queue-Times and ThemeParks.wiki APIs.

    Returns a list of dicts with: name, wait_time, is_open, duration, zone, tier, land.
    """
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    rides_meta = PARK_RIDES.get(park_key, {})

    # Fetch from Queue-Times (primary source for wait times)
    qt_data = fetch_wait_times(park)

    # Fetch from ThemeParks.wiki (for additional status info)
    try:
        live_data = fetch_live(park)
        wiki_status = {}
        for e in live_data.get("liveData", []):
            if e.get("entityType") in ("ATTRACTION", "RIDE"):
                wiki_status[e["name"]] = {
                    "status": e.get("status", "OPERATING"),
                    "wait": e.get("queue", {}).get("STANDBY", {}).get("waitTime"),
                }
    except Exception:
        wiki_status = {}

    rides = []
    for land in qt_data.get("lands", []):
        for ride in land.get("rides", []):
            name = ride["name"]

            # Filter out carousels, shows, experiences, and other non-rides
            if name in EXCLUDED_ATTRACTIONS:
                continue
            if any(name.endswith(suffix) for suffix in _EXCLUDED_SUFFIXES):
                continue

            matched = _match_ride_name(name, rides_meta)
            meta = rides_meta.get(matched, {}) if matched else {}

            # Check wiki status for closure override
            wiki = wiki_status.get(name, {})
            is_open = ride.get("is_open", False)
            if wiki.get("status") == "CLOSED":
                is_open = False

            rides.append({
                "name": name,
                "wait_time": ride.get("wait_time", 0),
                "is_open": is_open,
                "duration": meta.get("duration", 3),
                "zone": meta.get("zone", "unknown"),
                "tier": meta.get("tier", "small"),
                "land": land.get("name", "Unknown"),
            })

    return rides

def filter_closed_rides(rides):
    """Remove closed rides, return (open_rides, closed_names)."""
    open_rides = [r for r in rides if r["is_open"]]
    closed = [r["name"] for r in rides if not r["is_open"]]
    return open_rides, closed

def select_rides(open_rides, must_rides=None):
    """Select rides to visit. Uses must-ride list or auto-generates a balanced mix.

    Returns (ordered_candidates, warnings).
    Must-rides are placed first; remaining open rides fill the rest.
    """
    if must_rides:
        selected = []
        warnings = []
        for mr in must_rides:
            found = None
            mr_norm = _normalize_ride_name(mr)
            for r in open_rides:
                if r["name"].lower() == mr.lower().strip():
                    found = r
                    break
                if _normalize_ride_name(r["name"]) == mr_norm:
                    found = r
                    break
            if not found:
                partial_matches = []
                for r in open_rides:
                    if mr.lower().strip() in r["name"].lower() or r["name"].lower() in mr.lower().strip():
                        partial_matches.append(r)
                if partial_matches:
                    found = partial_matches[0]
                    if len(partial_matches) > 1:
                        names = ", ".join(r["name"] for r in partial_matches)
                        warnings.append(
                            f"'{mr}' matched multiple rides: {names}. "
                            f"Using '{found['name']}'. Be more specific to avoid ambiguity."
                        )
            if found:
                if found not in selected:
                    found["must_ride"] = True
                    selected.append(found)
            else:
                warnings.append(f"'{mr}' is closed or not found")
                sub_found = False
                # Try big-tier substitution first
                for r in open_rides:
                    if r["tier"] == "big" and r not in selected:
                        r["substituted_for"] = mr
                        r["must_ride"] = True
                        selected.append(r)
                        warnings.append(f"  -> Substituted: {r['name']}")
                        sub_found = True
                        break
                # Fall back to small-tier if no big-tier available
                if not sub_found:
                    for r in open_rides:
                        if r["tier"] == "small" and r not in selected:
                            r["substituted_for"] = mr
                            r["must_ride"] = True
                            selected.append(r)
                            warnings.append(f"  -> Substituted (small-tier): {r['name']}")
                            sub_found = True
                            break
        remaining = [r for r in open_rides if r not in selected]
        remaining.sort(key=lambda r: (0 if r["tier"] == "big" else 1, r["wait_time"]))
        selected.extend(remaining)
        return selected, warnings

    # Auto-select: balanced mix of big (60%) and small (40%)
    big = [r for r in open_rides if r["tier"] == "big"]
    small = [r for r in open_rides if r["tier"] == "small"]
    big.sort(key=lambda r: r["wait_time"])
    small.sort(key=lambda r: r["wait_time"])
    selected = []
    bi, si = 0, 0
    while bi < len(big) or si < len(small):
        if bi < len(big):
            selected.append(big[bi]); bi += 1
        if bi < len(big):
            selected.append(big[bi]); bi += 1
        if si < len(small):
            selected.append(small[si]); si += 1
        if bi < len(big):
            selected.append(big[bi]); bi += 1
        if si < len(small):
            selected.append(small[si]); si += 1
    return selected, []

def _greedy_schedule(pool, park_key, current_zone, current_time, end_time):
    """Run greedy nearest-neighbor on *pool*, returning (scheduled, zone, time).

    Picks rides from *pool* minimizing (walk + wait) that fit before end_time.
    Returns the list of scheduled stop dicts, the final zone, and the final time.
    """
    route = []
    remaining = list(pool)

    while remaining and current_time < end_time:
        best = None
        best_score = float("inf")

        for ride in remaining:
            walk = _zone_walk_time(park_key, current_zone, ride["zone"])
            wait = ride["wait_time"]
            dur = ride["duration"]
            total = walk + wait + dur
            finish = current_time + timedelta(minutes=total)
            if finish > end_time:
                continue
            score = walk + wait
            if score < best_score:
                best_score = score
                best = ride

        if best is None:
            break

        walk = _zone_walk_time(park_key, current_zone, best["zone"])
        arrive_at = current_time + timedelta(minutes=walk)
        board_at = arrive_at + timedelta(minutes=best["wait_time"])
        finish_at = board_at + timedelta(minutes=best["duration"])

        route.append({
            "name": best["name"],
            "tier": best["tier"],
            "land": best.get("land", ""),
            "walk_min": walk,
            "wait_min": best["wait_time"],
            "ride_min": best["duration"],
            "arrive_at": arrive_at.strftime("%I:%M %p"),
            "board_at": board_at.strftime("%I:%M %p"),
            "finish_at": finish_at.strftime("%I:%M %p"),
            "is_must_ride": best.get("must_ride", False),
            "substituted_for": best.get("substituted_for"),
        })

        current_time = finish_at
        current_zone = best["zone"]
        remaining.remove(best)

    return route, current_zone, current_time

def calculate_route(candidates, park, arrive_str, duration_hours):
    """Order rides using nearest-neighbor greedy to minimize walk+wait time.

    Must-rides are scheduled first so they appear at the top of the itinerary.
    Non-must-rides fill the remaining visit window afterward.

    Returns ordered list of stop dicts with timing info.
    """
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    entrance = PARK_ENTRANCE.get(park, PARK_ENTRANCE.get(park_key, "main_street"))

    try:
        today = datetime.now().strftime("%Y-%m-%d")
        current_time = datetime.strptime(f"{today} {arrive_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        current_time = datetime.now()

    end_time = current_time + timedelta(hours=duration_hours)
    current_zone = entrance

    # Split candidates into must-rides (scheduled first) and the rest
    must_pool = [r for r in candidates if r.get("must_ride")]
    rest_pool = [r for r in candidates if not r.get("must_ride")]

    # Phase 1: schedule must-rides first
    must_route, current_zone, current_time = _greedy_schedule(
        must_pool, park_key, current_zone, current_time, end_time
    )

    # Phase 2: fill remaining time with non-must-rides
    rest_route, current_zone, current_time = _greedy_schedule(
        rest_pool, park_key, current_zone, current_time, end_time
    )

    # Combine and number stops sequentially
    route = must_route + rest_route
    for i, stop in enumerate(route):
        stop["stop"] = i + 1

    return route

def build_itinerary(route, park, arrive_str, duration_hours):
    """Package route into a full itinerary result with summary stats."""
    total_walk = sum(s["walk_min"] for s in route)
    total_wait = sum(s["wait_min"] for s in route)
    total_ride = sum(s["ride_min"] for s in route)
    return {
        "stops": route,
        "summary": {
            "total_rides": len(route),
            "total_walk_min": total_walk,
            "total_wait_min": total_wait,
            "total_ride_min": total_ride,
            "total_min_used": total_walk + total_wait + total_ride,
            "duration_hours": duration_hours,
        },
    }

def format_itinerary(itinerary, crowd=None, park_hours=None):
    """Format itinerary as a readable table string for display."""
    lines = [""]
    if park_hours and park_hours.get("is_open_today"):
        for op in park_hours.get("operating_hours", []):
            open_t = op.get("opening_time", "N/A")
            close_t = op.get("closing_time", "N/A")
            lines.append(f"  Park Hours: {open_t} - {close_t}")
        for ex in park_hours.get("extra_hours", []):
            label = ex["type"].replace("_", " ").title()
            open_t = ex.get("opening_time", "N/A")
            close_t = ex.get("closing_time", "N/A")
            lines.append(f"  {label}: {open_t} - {close_t}")
        lines.append("")
    elif park_hours and not park_hours.get("is_open_today"):
        lines.append("  Park Hours: CLOSED today")
        lines.append("")
    lines.append("  #  | Ride                                     | Walk | Wait | Ride | Time")
    lines.append("  ---|------------------------------------------|------|------|------|---------------")
    for s in itinerary["stops"]:
        tag = " *" if s.get("is_must_ride") else ""
        sub = f" (sub for {s['substituted_for']})" if s.get("substituted_for") else ""
        suffix = f"{tag}{sub}"
        base_name = s["name"]
        max_base = 40 - len(suffix)
        if max_base < 10:
            max_base = 10
        if len(base_name) > max_base:
            base_name = base_name[:max_base - 3] + "..."
        name = f"{base_name}{suffix}"
        if len(name) > 40:
            name = name[:37] + "..."
        lines.append(
            f"  {s['stop']:>2} | {name:<40} | {s['walk_min']:>3}m | {s['wait_min']:>3}m | {s['ride_min']:>3}m | {s['arrive_at']}-{s['finish_at']}"
        )
    lines.append("  ---|------------------------------------------|------|------|------|---------------")
    sm = itinerary["summary"]
    lines.append(f"  Total rides: {sm['total_rides']}")
    lines.append(f"  Walk: {sm['total_walk_min']}m | Wait: {sm['total_wait_min']}m | Ride: {sm['total_ride_min']}m")
    hours = sm["total_min_used"] // 60
    mins = sm["total_min_used"] % 60
    lines.append(f"  Time used: {hours}h {mins:02d}m of {sm['duration_hours']}h 00m")
    if crowd:
        lines.append(f"  Crowd Level: {crowd.get('crowd_level', '?')}/10 ({crowd.get('label', '?')})")
    lines.append("")
    if any(s.get("is_must_ride") for s in itinerary["stops"]):
        lines.append("  * = must-ride")
    return "\n".join(lines)

def validate_plan_inputs(park="disneyland", arrive_time="09:00", duration_hours=8, must_rides=None):
    """Validate plan-route inputs without calling any APIs.

    Returns a dict with 'valid' (bool), 'issues' (list of problem strings),
    and 'suggestions' (list of fix suggestions).
    """
    issues = []
    suggestions = []

    # Validate park
    if park.lower() not in QUEUE_TIMES_IDS:
        valid_parks = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
        issues.append(f"Unknown park: '{park}'")
        suggestions.append(f"Valid parks: {valid_parks}")

    # Validate duration
    try:
        dur = float(duration_hours)
        if dur <= 0:
            issues.append(f"Invalid duration: {duration_hours}h (must be > 0)")
            suggestions.append("Example: --hours 4")
    except (ValueError, TypeError):
        issues.append(f"Duration is not a number: '{duration_hours}'")
        suggestions.append("Use a numeric value, e.g., --hours 8")

    # Validate arrival time
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        datetime.strptime(f"{today} {arrive_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        issues.append(f"Invalid arrival time: '{arrive_time}'")
        suggestions.append("Use HH:MM 24-hour format (e.g., 09:00, 14:30, 21:00)")

    # Validate must-rides against static data
    if must_rides:
        park_key = "disneyland" if park.lower() in ("disneyland", "dl") else park.lower()
        rides_meta = PARK_RIDES.get(park_key, {})
        for mr in must_rides:
            mr_stripped = mr.strip()
            if not mr_stripped:
                continue
            matched = _match_ride_name(mr_stripped, rides_meta)
            if not matched:
                issues.append(f"Must-ride '{mr_stripped}' not found in {park_key} static data")
                close_matches = []
                mr_lower = mr_stripped.lower()
                for known in rides_meta:
                    if mr_lower in known.lower() or known.lower() in mr_lower:
                        close_matches.append(known)
                if close_matches:
                    suggestions.append(f"  Did you mean: {', '.join(close_matches)}?")
                else:
                    suggestions.append(f"  Ride may exist but is not in our database (will use defaults)")

    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "suggestions": suggestions,
        "inputs_checked": {
            "park": park,
            "arrive_time": arrive_time,
            "duration_hours": duration_hours,
            "must_rides": must_rides or [],
        },
    }

def _get_park_closing(park):
    """Fetch today's park closing time as a naive local datetime, or None."""
    try:
        sched = fetch_schedule(park)
        today_str = datetime.now().strftime("%Y-%m-%d")
        for entry in sched.get("schedule", []):
            if entry.get("date") == today_str and entry.get("type") == "OPERATING":
                close_str = entry.get("closingTime", "")
                if not close_str:
                    continue
                close_str = close_str.replace("Z", "+00:00")
                dt = datetime.fromisoformat(close_str)
                if dt.tzinfo is not None:
                    return datetime.fromtimestamp(dt.timestamp())
                return dt
    except Exception:
        pass
    return None

def plan_route(park="disneyland", arrive_time="09:00", duration_hours=8, must_rides=None):
    """Orchestrate route planning: fetch data, select rides, optimize, build itinerary."""
    timestamp = datetime.now().isoformat()

    # Validate park name
    if park.lower() not in QUEUE_TIMES_IDS:
        valid_parks = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
        return {
            "error": (
                f"Unknown park: '{park}'. "
                f"Valid parks: {valid_parks}"
            ),
            "timestamp": timestamp,
        }

    # Validate duration > 0
    if duration_hours <= 0:
        return {
            "error": (
                f"Invalid visit duration: {duration_hours}h. "
                "Duration must be greater than 0. Example: --hours 4"
            ),
            "timestamp": timestamp,
        }

    # Validate and parse arrival time (must be HH:MM 24-hour format)
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        arrive_dt = datetime.strptime(f"{today} {arrive_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return {
            "error": (
                f"Invalid arrival time: '{arrive_time}'. "
                "Use HH:MM 24-hour format (e.g., 09:00, 14:30, 21:00)."
            ),
            "timestamp": timestamp,
        }

    # Sanitize must-rides: strip whitespace, remove empty entries
    dedup_warnings = []
    if must_rides:
        must_rides = [r.strip() for r in must_rides if r and r.strip()]
        if not must_rides:
            must_rides = None

    # Deduplicate must-rides (case-insensitive), warn about duplicates
    if must_rides:
        seen = set()
        unique = []
        for mr in must_rides:
            key = mr.lower()
            if key in seen:
                dedup_warnings.append(f"Duplicate must-ride '{mr}' removed from list.")
            else:
                seen.add(key)
                unique.append(mr)
        must_rides = unique if unique else None

    # Edge case 1: Cap visit duration at park closing time
    effective_hours = duration_hours
    park_hours_warnings = []
    closing_dt = _get_park_closing(park)
    if closing_dt:
        if arrive_dt >= closing_dt:
            return {
                "error": (
                    f"Park closes at {closing_dt.strftime('%I:%M %p')} — "
                    f"arrival at {arrive_time} is too late."
                ),
                "timestamp": timestamp,
            }
        planned_end = arrive_dt + timedelta(hours=duration_hours)
        if planned_end > closing_dt:
            effective_hours = max(0, (closing_dt - arrive_dt).total_seconds() / 3600)
            park_hours_warnings.append(
                f"Park closes at {closing_dt.strftime('%I:%M %p')}. "
                f"Visit capped to {effective_hours:.1f}h (requested {duration_hours}h)."
            )

    # Fetch live data (refreshed on every call)
    all_rides = fetch_live_ride_data(park)
    open_rides, closed = filter_closed_rides(all_rides)

    if not open_rides:
        return {"error": "No open rides found", "closed_rides": closed, "timestamp": timestamp}

    candidates, warnings = select_rides(open_rides, must_rides)
    route = calculate_route(candidates, park, arrive_time, effective_hours)
    itinerary = build_itinerary(route, park, arrive_time, effective_hours)

    # Diagnose empty routes
    if not route and candidates:
        park_key = "disneyland" if park in ("disneyland", "dl") else park
        entrance = PARK_ENTRANCE.get(park, PARK_ENTRANCE.get(park_key, "main_street"))
        avail_mins = effective_hours * 60
        shortest = None
        for c in candidates:
            walk = _zone_walk_time(park_key, entrance, c["zone"])
            total = walk + c["wait_time"] + c["duration"]
            if shortest is None or total < shortest:
                shortest = total
        if shortest is not None:
            warnings.append(
                f"No rides fit in {effective_hours:.1f}h ({avail_mins:.0f}m). "
                f"Shortest ride needs ~{shortest}m (walk+wait+ride). "
                "Try a longer visit or check back when wait times drop."
            )

    # Edge case 2: Warn about must-rides that couldn't fit in the time window
    if must_rides:
        routed_names_lower = {s["name"].lower() for s in route}
        park_key = "disneyland" if park in ("disneyland", "dl") else park
        for c in candidates:
            if not c.get("must_ride"):
                continue
            if c["name"].lower() not in routed_names_lower:
                walk_est = _zone_walk_time(
                    park_key,
                    PARK_ENTRANCE.get(park, "main_street"),
                    c["zone"],
                )
                total_needed = walk_est + c["wait_time"] + c["duration"]
                warnings.append(
                    f"Must-ride '{c['name']}' ({c['wait_time']}m wait, "
                    f"~{total_needed}m total) could not fit in the remaining time."
                )

    # Merge all warnings: dedup first, park-hours, then ride-selection
    all_warnings = dedup_warnings + park_hours_warnings + warnings

    try:
        crowd = fetch_crowd_level(park)
    except Exception:
        crowd = None

    try:
        sched = fetch_schedule(park)
        today_str = datetime.now().strftime("%Y-%m-%d")
        today_entries = filter_schedule_by_date(sched, today_str)
        park_hours = _extract_park_hours_from_schedule(today_entries, park)
    except Exception:
        park_hours = None

    return {
        "park": park,
        "arrive_time": arrive_time,
        "duration_hours": duration_hours,
        "effective_hours": round(effective_hours, 1),
        "park_closing": closing_dt.strftime("%I:%M %p") if closing_dt else None,
        "timestamp": timestamp,
        "data_source_note": "Wait times refreshed at query time. Re-run for updated predictions.",
        "must_rides_requested": must_rides or [],
        "warnings": all_warnings,
        "closed_rides": closed,
        "crowd": crowd,
        "park_hours": park_hours,
        "itinerary": itinerary,
    }

# ---------------------------------------------------------------------------
# Cross-park (multi-park) route planner
# ---------------------------------------------------------------------------
def _normalize_park(park_str):
    p = park_str.strip().lower()
    if p in ("disneyland", "dl"):
        return "disneyland"
    if p == "dca":
        return "dca"
    return p

def _parse_must_rides_multi(must_rides_raw):
    """Parse park-prefixed must-rides like 'dl:Space Mountain,dca:Radiator Springs'.
    Returns {park_key: [ride_names]}. Rides without a prefix go to 'unassigned'."""
    result = {"disneyland": [], "dca": [], "unassigned": []}
    if not must_rides_raw:
        return result
    for entry in must_rides_raw:
        entry = entry.strip()
        if not entry:
            continue
        if ":" in entry:
            prefix, ride = entry.split(":", 1)
            park = _normalize_park(prefix)
            if park in result:
                result[park].append(ride.strip())
            else:
                result["unassigned"].append(entry)
        else:
            result["unassigned"].append(entry)
    return result

def validate_multi_plan_inputs(parks=None, arrive_time="09:00", total_hours=10,
                                split=None, must_rides=None):
    issues = []
    suggestions = []

    if parks is None:
        parks = ["disneyland", "dca"]

    if len(parks) < 2:
        issues.append("Multi-park planning requires at least 2 parks")
        suggestions.append("Example: --parks dl,dca")

    for p in parks:
        if p.lower() not in QUEUE_TIMES_IDS:
            valid_parks = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
            issues.append(f"Unknown park: '{p}'")
            suggestions.append(f"Valid parks: {valid_parks}")

    normalized = [_normalize_park(p) for p in parks]
    if len(set(normalized)) < len(normalized):
        issues.append("Duplicate parks in parks list")
        suggestions.append("Each park should appear only once")

    try:
        today = datetime.now().strftime("%Y-%m-%d")
        datetime.strptime(f"{today} {arrive_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        issues.append(f"Invalid arrival time: '{arrive_time}'")
        suggestions.append("Use HH:MM 24-hour format (e.g., 09:00, 14:30)")

    try:
        th = float(total_hours)
        if th <= 0:
            issues.append(f"Invalid total hours: {total_hours} (must be > 0)")
            suggestions.append("Example: --hours 10")
    except (ValueError, TypeError):
        issues.append(f"Total hours is not a number: '{total_hours}'")
        suggestions.append("Use a numeric value, e.g., --hours 10")

    if split:
        if len(split) != len(parks):
            issues.append(f"Split has {len(split)} values but {len(parks)} parks specified")
            suggestions.append(f"Provide {len(parks)} values, e.g., --split 5,5")
        else:
            try:
                split_sum = sum(float(s) for s in split)
                cross_park_mins = CROSS_PARK_WALK_TIME * (len(parks) - 1)
                available = float(total_hours) * 60 - cross_park_mins
                if split_sum * 60 > available + 1:
                    issues.append(
                        f"Split totals {split_sum}h but only "
                        f"{available / 60:.1f}h available after {cross_park_mins}m cross-park walk"
                    )
                    suggestions.append("Reduce split values or increase total hours")
            except (ValueError, TypeError):
                issues.append("Split values must be numbers")
                suggestions.append("Example: --split 5,5")

    if must_rides:
        parsed = _parse_must_rides_multi(must_rides)
        for park_key in ("disneyland", "dca"):
            if parsed[park_key]:
                rides_meta = PARK_RIDES.get(park_key, {})
                for mr in parsed[park_key]:
                    matched = _match_ride_name(mr.strip(), rides_meta)
                    if not matched:
                        issues.append(f"Must-ride '{mr}' not found in {park_key} static data")
                        close_matches = [k for k in rides_meta if mr.lower() in k.lower() or k.lower() in mr.lower()]
                        if close_matches:
                            suggestions.append(f"  Did you mean: {', '.join(close_matches)}?")
        if parsed["unassigned"]:
            for mr in parsed["unassigned"]:
                found_in = []
                for pk in ("disneyland", "dca"):
                    rides_meta = PARK_RIDES.get(pk, {})
                    if _match_ride_name(mr.strip(), rides_meta):
                        found_in.append(pk)
                if not found_in:
                    issues.append(f"Must-ride '{mr}' not found in any park and has no park prefix")
                    suggestions.append(f"Use park prefix: dl:{mr} or dca:{mr}")

    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "suggestions": suggestions,
        "inputs_checked": {
            "parks": parks,
            "arrive_time": arrive_time,
            "total_hours": total_hours,
            "split": split,
            "must_rides": must_rides or [],
        },
    }

def plan_route_multi(parks=None, arrive_time="09:00", total_hours=10,
                      split=None, must_rides=None):
    timestamp = datetime.now().isoformat()

    if parks is None:
        parks = ["disneyland", "dca"]
    parks = [_normalize_park(p) for p in parks]

    # Validate parks
    for p in parks:
        if p not in QUEUE_TIMES_IDS:
            valid = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
            return {"error": f"Unknown park: '{p}'. Valid parks: {valid}", "timestamp": timestamp}

    if len(set(parks)) < len(parks):
        return {"error": "Duplicate parks in parks list", "timestamp": timestamp}

    if total_hours <= 0:
        return {"error": f"Invalid total hours: {total_hours}h. Must be > 0.", "timestamp": timestamp}

    try:
        today = datetime.now().strftime("%Y-%m-%d")
        arrive_dt = datetime.strptime(f"{today} {arrive_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return {"error": f"Invalid arrival time: '{arrive_time}'.", "timestamp": timestamp}

    # Parse must-rides by park
    parsed_mr = _parse_must_rides_multi(must_rides)

    # Resolve unassigned must-rides to their parks
    for mr in parsed_mr.get("unassigned", []):
        resolved = False
        for pk in parks:
            rides_meta = PARK_RIDES.get(pk, {})
            if _match_ride_name(mr.strip(), rides_meta):
                parsed_mr[pk].append(mr.strip())
                resolved = True
                break
        if not resolved:
            parsed_mr[parks[0]].append(mr.strip())
    parsed_mr.pop("unassigned", None)

    # Calculate per-park hours
    cross_walk_total = CROSS_PARK_WALK_TIME * (len(parks) - 1)
    available_mins = total_hours * 60 - cross_walk_total

    if available_mins <= 0:
        return {
            "error": (
                f"Not enough time: {total_hours}h total minus "
                f"{cross_walk_total}m cross-park walk leaves no ride time."
            ),
            "timestamp": timestamp,
        }

    if split:
        if len(split) != len(parks):
            return {
                "error": f"Split has {len(split)} values but {len(parks)} parks",
                "timestamp": timestamp,
            }
        try:
            park_hours_list = [float(s) for s in split]
        except (ValueError, TypeError):
            return {"error": "Split values must be numbers", "timestamp": timestamp}
        split_total_mins = sum(h * 60 for h in park_hours_list)
        if split_total_mins > available_mins + 1:
            return {
                "error": (
                    f"Split totals {split_total_mins / 60:.1f}h but only "
                    f"{available_mins / 60:.1f}h available"
                ),
                "timestamp": timestamp,
            }
    else:
        # Auto-split: proportional to estimated must-ride time (walk+wait+duration)
        # Falls back to equal split when no must-rides are specified.
        mr_time_estimates = []
        for pk in parks:
            pk_mrs = parsed_mr.get(pk, [])
            if not pk_mrs:
                mr_time_estimates.append(0)
                continue
            pk_key = "disneyland" if pk in ("disneyland", "dl") else pk
            rides_meta = PARK_RIDES.get(pk_key, {})
            entrance = PARK_ENTRANCE.get(pk, PARK_ENTRANCE.get(pk_key, "main_street"))
            total_est = 0
            for mr_name in pk_mrs:
                matched = _match_ride_name(mr_name, rides_meta)
                if matched:
                    meta = rides_meta[matched]
                    walk = _zone_walk_time(pk_key, entrance, meta["zone"])
                    # Use a moderate wait estimate (30 min) since live data
                    # is not yet fetched at split time; duration from static data
                    wait_est = 30
                    total_est += walk + wait_est + meta["duration"]
                else:
                    # Unknown ride: use conservative default (walk 5 + wait 30 + ride 3)
                    total_est += 38
            mr_time_estimates.append(total_est)

        # If all parks have must-rides, split by estimated time needed
        # If no parks have must-rides, split equally
        # If mixed, give parks without must-rides a baseline equal share
        has_any_mr = any(e > 0 for e in mr_time_estimates)
        if has_any_mr:
            # Give parks with no must-rides a minimum baseline of the average
            # estimate so they still get reasonable ride time
            nonzero = [e for e in mr_time_estimates if e > 0]
            baseline = min(nonzero) if nonzero else 1
            weights = [max(baseline, e) for e in mr_time_estimates]
        else:
            weights = [1] * len(parks)
        total_weight = sum(weights)
        park_hours_list = [(w / total_weight) * (available_mins / 60) for w in weights]

    all_warnings = []
    all_closed = {}
    park_results = []
    current_time = arrive_dt

    for idx, park in enumerate(parks):
        if idx > 0:
            # Add cross-park walk transition
            current_time = current_time + timedelta(minutes=CROSS_PARK_WALK_TIME)

        park_mr = parsed_mr.get(park, [])
        pk_hours = park_hours_list[idx]

        # Fetch live ride data for this park
        try:
            all_rides = fetch_live_ride_data(park)
        except Exception as e:
            all_warnings.append(f"Failed to fetch {park} data: {e}")
            park_results.append({
                "park": park,
                "hours": pk_hours,
                "stops": [],
                "closed_rides": [],
            })
            current_time = current_time + timedelta(hours=pk_hours)
            continue

        open_rides, closed = filter_closed_rides(all_rides)
        all_closed[park] = closed

        if not open_rides:
            all_warnings.append(f"No open rides found at {PARK_NAMES.get(park, park)}")
            park_results.append({
                "park": park,
                "hours": pk_hours,
                "stops": [],
                "closed_rides": closed,
            })
            current_time = current_time + timedelta(hours=pk_hours)
            continue

        candidates, warnings = select_rides(open_rides, park_mr if park_mr else None)
        all_warnings.extend(warnings)

        park_key = "disneyland" if park in ("disneyland", "dl") else park
        entrance = PARK_ENTRANCE.get(park, PARK_ENTRANCE.get(park_key, "main_street"))

        end_time = current_time + timedelta(hours=pk_hours)
        current_zone = entrance

        must_pool = [r for r in candidates if r.get("must_ride")]
        rest_pool = [r for r in candidates if not r.get("must_ride")]

        must_route, current_zone, current_time_after = _greedy_schedule(
            must_pool, park_key, current_zone, current_time, end_time
        )
        rest_route, current_zone, current_time_after = _greedy_schedule(
            rest_pool, park_key, current_zone, current_time_after, end_time
        )

        route = must_route + rest_route
        for s in route:
            s["park"] = park

        # Warn about must-rides that could not fit in the time window
        if park_mr:
            routed_names_lower = {s["name"].lower() for s in route}
            for c in candidates:
                if not c.get("must_ride"):
                    continue
                if c["name"].lower() not in routed_names_lower:
                    walk_est = _zone_walk_time(
                        park_key, entrance, c["zone"]
                    )
                    total_needed = walk_est + c["wait_time"] + c["duration"]
                    pk_name = PARK_NAMES.get(park, park)
                    all_warnings.append(
                        f"Must-ride '{c['name']}' at {pk_name} ({c['wait_time']}m wait, "
                        f"~{total_needed}m total) could not fit in the remaining time."
                    )

        park_results.append({
            "park": park,
            "hours": pk_hours,
            "stops": route,
            "closed_rides": closed,
        })

        current_time = current_time_after

    # Build combined itinerary
    all_stops = []
    stop_num = 1
    for idx, pr in enumerate(park_results):
        if idx > 0:
            all_stops.append({
                "type": "park_hop",
                "from_park": parks[idx - 1],
                "to_park": parks[idx],
                "walk_min": CROSS_PARK_WALK_TIME,
                "stop": stop_num,
            })
            stop_num += 1
        for s in pr["stops"]:
            s["stop"] = stop_num
            all_stops.append(s)
            stop_num += 1

    total_walk = sum(s.get("walk_min", 0) for s in all_stops if s.get("type") != "park_hop")
    total_wait = sum(s.get("wait_min", 0) for s in all_stops)
    total_ride = sum(s.get("ride_min", 0) for s in all_stops)
    total_transition = sum(
        s.get("walk_min", 0) for s in all_stops if s.get("type") == "park_hop"
    )
    ride_stops = [s for s in all_stops if s.get("type") != "park_hop"]

    # Fetch crowd levels for both parks
    crowd_data = {}
    for pk in parks:
        try:
            crowd_data[pk] = fetch_crowd_level(pk)
        except Exception:
            crowd_data[pk] = None

    return {
        "parks": parks,
        "arrive_time": arrive_time,
        "total_hours": total_hours,
        "split_hours": park_hours_list,
        "cross_park_walk_min": cross_walk_total,
        "timestamp": timestamp,
        "data_source_note": "Wait times refreshed at query time. Re-run for updated predictions.",
        "must_rides_requested": must_rides or [],
        "warnings": all_warnings,
        "closed_rides": all_closed,
        "crowd": crowd_data,
        "park_results": park_results,
        "itinerary": {
            "stops": all_stops,
            "summary": {
                "total_rides": len(ride_stops),
                "total_walk_min": total_walk,
                "total_wait_min": total_wait,
                "total_ride_min": total_ride,
                "total_transition_min": total_transition,
                "total_min_used": total_walk + total_wait + total_ride + total_transition,
                "total_hours": total_hours,
            },
        },
    }

def format_multi_itinerary(result):
    lines = [""]
    parks = result.get("parks", [])
    split_hours = result.get("split_hours", [])

    for i, pk in enumerate(parks):
        pk_name = PARK_NAMES.get(pk, pk)
        hrs = split_hours[i] if i < len(split_hours) else "?"
        lines.append(f"  {pk_name}: {hrs:.1f}h")
    lines.append(f"  Cross-park walk: {result.get('cross_park_walk_min', 0)}m")
    lines.append("")

    # Crowd levels
    crowd = result.get("crowd", {})
    for pk in parks:
        c = crowd.get(pk)
        if c:
            pk_name = PARK_NAMES.get(pk, pk)
            lines.append(f"  {pk_name} Crowd: {c.get('crowd_level', '?')}/10 ({c.get('label', '?')})")
    if crowd:
        lines.append("")

    lines.append("  #  | Ride                                     | Walk | Wait | Ride | Time")
    lines.append("  ---|------------------------------------------|------|------|------|---------------")

    current_park = None
    for s in result["itinerary"]["stops"]:
        if s.get("type") == "park_hop":
            from_name = PARK_NAMES.get(s["from_park"], s["from_park"])
            to_name = PARK_NAMES.get(s["to_park"], s["to_park"])
            hop_line = f"  >> | PARK HOP: {from_name} -> {to_name}"
            pad = 40 - len(f"PARK HOP: {from_name} -> {to_name}")
            if pad < 0:
                pad = 0
            lines.append(
                f"  >> | PARK HOP: {from_name} -> {to_name}{' ' * pad} | {s['walk_min']:>3}m |      |      |"
            )
            current_park = s["to_park"]
            continue

        ride_park = s.get("park", "")
        if ride_park != current_park:
            pk_name = PARK_NAMES.get(ride_park, ride_park)
            lines.append(f"  -- | --- {pk_name} ---")
            current_park = ride_park

        tag = " *" if s.get("is_must_ride") else ""
        sub = f" (sub for {s['substituted_for']})" if s.get("substituted_for") else ""
        suffix = f"{tag}{sub}"
        base_name = s["name"]
        max_base = 40 - len(suffix)
        if max_base < 10:
            max_base = 10
        if len(base_name) > max_base:
            base_name = base_name[:max_base - 3] + "..."
        name = f"{base_name}{suffix}"
        if len(name) > 40:
            name = name[:37] + "..."
        lines.append(
            f"  {s['stop']:>2} | {name:<40} | {s['walk_min']:>3}m | {s['wait_min']:>3}m | {s['ride_min']:>3}m | {s['arrive_at']}-{s['finish_at']}"
        )

    lines.append("  ---|------------------------------------------|------|------|------|---------------")
    sm = result["itinerary"]["summary"]
    lines.append(f"  Total rides: {sm['total_rides']}")
    lines.append(f"  Walk: {sm['total_walk_min']}m | Wait: {sm['total_wait_min']}m | Ride: {sm['total_ride_min']}m | Park hop: {sm['total_transition_min']}m")
    hours = sm["total_min_used"] // 60
    mins = sm["total_min_used"] % 60
    lines.append(f"  Time used: {hours}h {mins:02d}m of {sm['total_hours']}h 00m")
    lines.append("")
    if any(s.get("is_must_ride") for s in result["itinerary"]["stops"] if s.get("type") != "park_hop"):
        lines.append("  * = must-ride")
    return "\n".join(lines)

# ---------------------------------------------------------------------------
# Route map visualization (Leaflet / OpenStreetMap)
# ---------------------------------------------------------------------------
# Color palette for route segments — visually distinct, high-contrast
_MAP_COLORS = [
    "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
    "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
    "#dcbeff", "#9A6324", "#800000", "#aaffc3", "#808000",
    "#000075", "#a9a9a9",
]

def _get_ride_gps(ride_name, park):
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    gps = RIDE_GPS.get(park_key, {})
    if ride_name in gps:
        return gps[ride_name]
    # Case-insensitive fallback
    for k, v in gps.items():
        if k.lower() == ride_name.lower():
            return v
    return None

def _build_leaflet_html(center_lat, center_lng, zoom, markers, polylines, title):
    marker_js_parts = []
    for m in markers:
        color = m.get("color", "#e6194b")
        label = m.get("label", "")
        popup = m.get("popup", "")
        lat, lng = m["lat"], m["lng"]
        if m.get("type") == "entrance":
            marker_js_parts.append(
                f'L.marker([{lat}, {lng}], {{icon: L.divIcon({{className: "entrance-icon", '
                f'html: \'<div style="background:{color};width:14px;height:14px;'
                f'border:2px solid #333;transform:rotate(45deg);"></div>\', '
                f'iconSize: [18, 18], iconAnchor: [9, 9]}})}}).addTo(map)'
                f'.bindPopup("{popup}")'
                f'.bindTooltip("{label}", {{permanent: true, direction: "top", '
                f'className: "ride-label", offset: [0, -16]}});'
            )
        else:
            marker_js_parts.append(
                f'L.circleMarker([{lat}, {lng}], '
                f'{{radius: 10, fillColor: "{color}", color: "#333", weight: 2, '
                f'opacity: 1, fillOpacity: 0.85}})'
                f'.addTo(map).bindPopup("{popup}")'
                f'.bindTooltip("{label}", {{permanent: true, direction: "top", '
                f'className: "ride-label", offset: [0, -12]}});'
            )
    markers_js = "\n        ".join(marker_js_parts)

    polyline_js_parts = []
    for p in polylines:
        coords = p["coords"]
        color = p.get("color", "#e6194b")
        dash = p.get("dash", "")
        weight = p.get("weight", 3)
        coords_str = ", ".join(f"[{lat}, {lng}]" for lat, lng in coords)
        dash_opt = f', dashArray: "{dash}"' if dash else ""
        polyline_js_parts.append(
            f'L.polyline([{coords_str}], '
            f'{{color: "{color}", weight: {weight}, opacity: 0.8{dash_opt}}})'
            f'.addTo(map);'
        )
        # Add arrow decorator using a small triangle marker at the midpoint
        if len(coords) >= 2:
            end_lat, end_lng = coords[-1]
            polyline_js_parts.append(
                f'L.circleMarker([{end_lat}, {end_lng}], '
                f'{{radius: 4, fillColor: "{color}", color: "{color}", '
                f'weight: 1, fillOpacity: 1}}).addTo(map);'
            )
    polylines_js = "\n        ".join(polyline_js_parts)

    # Build legend entries from markers
    legend_items = []
    for m in markers:
        color = m.get("color", "#e6194b")
        label = m.get("legend", m.get("label", ""))
        if label:
            if m.get("type") == "entrance":
                legend_items.append(
                    f'<div style="margin:2px 0;">'
                    f'<span style="display:inline-block;width:10px;height:10px;'
                    f'background:{color};border:1px solid #333;'
                    f'transform:rotate(45deg);margin-right:8px;'
                    f'vertical-align:middle;"></span>{label}</div>'
                )
            else:
                legend_items.append(
                    f'<div style="margin:2px 0;">'
                    f'<span style="display:inline-block;width:12px;height:12px;'
                    f'border-radius:50%;background:{color};margin-right:6px;'
                    f'vertical-align:middle;"></span>{label}</div>'
                )
    legend_html = "".join(legend_items)

    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        body {{ margin: 0; padding: 0; }}
        #map {{ width: 100vw; height: 100vh; }}
        .ride-label {{
            background: rgba(255,255,255,0.9);
            border: 1px solid #333;
            border-radius: 3px;
            padding: 2px 6px;
            font-size: 11px;
            font-weight: bold;
            white-space: nowrap;
        }}
        .legend {{
            position: absolute;
            bottom: 20px;
            left: 20px;
            background: rgba(255,255,255,0.92);
            border: 2px solid #333;
            border-radius: 6px;
            padding: 10px 14px;
            font-size: 12px;
            max-height: 50vh;
            overflow-y: auto;
            z-index: 1000;
        }}
        .legend h4 {{ margin: 0 0 6px 0; font-size: 13px; }}
    </style>
</head>
<body>
    <div id="map"></div>
    <div class="legend">
        <h4>{title}</h4>
        {legend_html}
    </div>
    <script>
        var map = L.map('map').setView([{center_lat}, {center_lng}], {zoom});
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '&copy; OpenStreetMap contributors',
            maxZoom: 19
        }}).addTo(map);

        {markers_js}

        {polylines_js}
    </script>
</body>
</html>"""
    return html

def _cleanup_route_maps(output_dir, max_keep=2):
    try:
        files = [f for f in os.listdir(output_dir)
                 if f.startswith("route_map_") and f.endswith(".html")]
        if len(files) < 3:
            return
        files.sort(key=lambda f: os.path.getmtime(os.path.join(output_dir, f)))
        for f in files[:-max_keep]:
            os.remove(os.path.join(output_dir, f))
    except OSError:
        pass

def generate_route_map(result, output_dir=None):
    park = result.get("park", "disneyland")
    park_key = "disneyland" if park in ("disneyland", "dl") else park
    stops = result.get("itinerary", {}).get("stops", [])
    if not stops:
        return None

    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"
        )
    os.makedirs(output_dir, exist_ok=True)
    _cleanup_route_maps(output_dir)

    park_name = PARK_NAMES.get(park_key, park_key)
    markers = []
    coords_list = []

    for i, stop in enumerate(stops):
        gps = _get_ride_gps(stop["name"], park_key)
        if gps is None:
            continue
        lat, lng = gps
        color = _MAP_COLORS[i % len(_MAP_COLORS)]
        tag = " [MUST-RIDE]" if stop.get("is_must_ride") else ""
        markers.append({
            "lat": lat,
            "lng": lng,
            "color": color,
            "label": f"{stop['stop']}. {stop['name']}",
            "popup": (
                f"<b>#{stop['stop']} {stop['name']}</b>{tag}<br>"
                f"Walk: {stop['walk_min']}m | Wait: {stop['wait_min']}m | "
                f"Ride: {stop['ride_min']}m<br>"
                f"{stop['arrive_at']} - {stop['finish_at']}"
            ),
            "legend": f"{stop['stop']}. {stop['name']}{tag}",
        })
        coords_list.append((lat, lng))

    # Add entrance marker (non-numbered diamond, not a ride bubble)
    entrance_gps = PARK_ENTRANCE_GPS.get(park_key)
    if entrance_gps:
        markers.insert(0, {
            "lat": entrance_gps[0],
            "lng": entrance_gps[1],
            "color": "#000000",
            "type": "entrance",
            "label": "Entrance",
            "popup": f"<b>{park_name} Entrance</b>",
            "legend": "Entrance",
        })
        coords_list.insert(0, entrance_gps)

    # Build polylines between consecutive stops using walkway pathfinding
    polylines = []
    ride_names = ["_entrance_"] + [s["name"] for s in stops if _get_ride_gps(s["name"], park_key)]
    for i in range(len(coords_list) - 1):
        color = _MAP_COLORS[i % len(_MAP_COLORS)]
        # Try walkway pathfinding for road-following lines
        walk_coords = None
        if i == 0 and entrance_gps:
            # Entrance to first ride
            if len(ride_names) > 1:
                walk_coords = _get_walk_path_from_entrance(ride_names[1], park_key)
        elif i > 0 and i < len(ride_names) - 1:
            walk_coords = _get_walk_path(ride_names[i], ride_names[i + 1], park_key)

        if walk_coords and len(walk_coords) >= 2:
            polylines.append({
                "coords": walk_coords,
                "color": color,
                "weight": 3,
            })
        else:
            # Fallback: straight line between the two points
            polylines.append({
                "coords": [coords_list[i], coords_list[i + 1]],
                "color": color,
                "weight": 3,
            })

    # Center on park
    center = entrance_gps if entrance_gps else (coords_list[0] if coords_list else (33.8121, -117.9190))
    title = f"{park_name} Route Map"

    html = _build_leaflet_html(center[0], center[1], 17, markers, polylines, title)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"route_map_{park_key}_{timestamp}.html"
    filepath = os.path.join(output_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    return filepath

def generate_multi_route_map(result, output_dir=None):
    parks = result.get("parks", [])
    all_stops = result.get("itinerary", {}).get("stops", [])
    if not all_stops:
        return None

    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"
        )
    os.makedirs(output_dir, exist_ok=True)
    _cleanup_route_maps(output_dir)

    markers = []
    coords_list = []
    park_colors = {}
    color_idx = 0

    # Add entrance markers for each park (non-numbered diamond markers)
    for pk in parks:
        pk_key = "disneyland" if pk in ("disneyland", "dl") else pk
        entrance_gps = PARK_ENTRANCE_GPS.get(pk_key)
        if entrance_gps:
            pk_name = PARK_NAMES.get(pk_key, pk_key)
            markers.append({
                "lat": entrance_gps[0],
                "lng": entrance_gps[1],
                "color": "#000000",
                "type": "entrance",
                "label": f"{pk_name} Entrance",
                "popup": f"<b>{pk_name} Entrance</b>",
                "legend": f"{pk_name} Entrance",
            })

    current_park = None
    prev_coord = None
    prev_ride_name = None
    prev_ride_park = None
    first_park_entrance_drawn = False

    # Initialize prev_coord to first park entrance so entrance-to-first-ride
    # line is drawn (matches single-park map behavior)
    if parks:
        first_pk_key = "disneyland" if parks[0] in ("disneyland", "dl") else parks[0]
        first_entrance = PARK_ENTRANCE_GPS.get(first_pk_key)
        if first_entrance:
            prev_coord = first_entrance

    for stop in all_stops:
        if stop.get("type") == "park_hop":
            # Draw dashed line between park entrances
            from_pk = "disneyland" if stop["from_park"] in ("disneyland", "dl") else stop["from_park"]
            to_pk = "disneyland" if stop["to_park"] in ("disneyland", "dl") else stop["to_park"]
            from_gps = PARK_ENTRANCE_GPS.get(from_pk)
            to_gps = PARK_ENTRANCE_GPS.get(to_pk)
            if from_gps and to_gps:
                coords_list.append(("hop", from_gps, to_gps, None, None, None))
            prev_coord = to_gps
            prev_ride_name = None
            prev_ride_park = to_pk
            current_park = stop["to_park"]
            continue

        ride_park = stop.get("park", current_park or parks[0])
        pk_key = "disneyland" if ride_park in ("disneyland", "dl") else ride_park

        if pk_key not in park_colors:
            # Assign a base color index for this park's segment
            park_colors[pk_key] = color_idx
            color_idx += 7  # offset so parks use different color ranges

        gps = _get_ride_gps(stop["name"], pk_key)
        if gps is None:
            continue

        lat, lng = gps
        stop_color_idx = park_colors[pk_key] + stop.get("stop", 0)
        color = _MAP_COLORS[stop_color_idx % len(_MAP_COLORS)]
        tag = " [MUST-RIDE]" if stop.get("is_must_ride") else ""
        pk_name = PARK_NAMES.get(pk_key, pk_key)

        markers.append({
            "lat": lat,
            "lng": lng,
            "color": color,
            "label": f"{stop['stop']}. {stop['name']}",
            "popup": (
                f"<b>#{stop['stop']} {stop['name']}</b> ({pk_name}){tag}<br>"
                f"Walk: {stop['walk_min']}m | Wait: {stop['wait_min']}m | "
                f"Ride: {stop['ride_min']}m<br>"
                f"{stop['arrive_at']} - {stop['finish_at']}"
            ),
            "legend": f"{stop['stop']}. {stop['name']} ({pk_name}){tag}",
        })

        # Draw walking line from previous stop or from entrance
        if prev_coord:
            coords_list.append(("walk", prev_coord, (lat, lng), color,
                                prev_ride_name, stop["name"], pk_key,
                                prev_ride_park))
        elif not first_park_entrance_drawn:
            # First ride of first park — draw from entrance
            entrance_gps = PARK_ENTRANCE_GPS.get(pk_key)
            if entrance_gps:
                coords_list.append(("walk", entrance_gps, (lat, lng), color,
                                    None, stop["name"], pk_key, pk_key))
            first_park_entrance_drawn = True

        prev_coord = (lat, lng)
        prev_ride_name = stop["name"]
        prev_ride_park = pk_key
        current_park = ride_park

    # Build polylines with walkway pathfinding
    polylines = []
    for entry in coords_list:
        if entry[0] == "hop":
            polylines.append({
                "coords": [entry[1], entry[2]],
                "color": "#555555",
                "weight": 4,
                "dash": "10, 8",
            })
        elif entry[0] == "walk":
            from_coord, to_coord, color = entry[1], entry[2], entry[3]
            from_ride, to_ride, to_park = entry[4], entry[5], entry[6]
            from_park = entry[7]
            walk_coords = None
            if from_ride and to_ride and from_park == to_park:
                # Both rides in same park — use walkway pathfinding
                walk_coords = _get_walk_path(from_ride, to_ride, to_park)
            elif from_ride is None and to_ride:
                # Coming from entrance (after park hop) — use entrance path
                walk_coords = _get_walk_path_from_entrance(to_ride, to_park)
            if walk_coords and len(walk_coords) >= 2:
                polylines.append({
                    "coords": walk_coords,
                    "color": color,
                    "weight": 3,
                })
            else:
                polylines.append({
                    "coords": [from_coord, to_coord],
                    "color": color,
                    "weight": 3,
                })

    # Center between parks
    all_lats = [m["lat"] for m in markers]
    all_lngs = [m["lng"] for m in markers]
    if all_lats and all_lngs:
        center_lat = sum(all_lats) / len(all_lats)
        center_lng = sum(all_lngs) / len(all_lngs)
    else:
        center_lat, center_lng = 33.8090, -117.9190

    park_names = [PARK_NAMES.get(p, p) for p in parks]
    title = f"Multi-Park Route: {' + '.join(park_names)}"

    html = _build_leaflet_html(center_lat, center_lng, 16, markers, polylines, title)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"route_map_multi_{timestamp}.html"
    filepath = os.path.join(output_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    return filepath

# ---------------------------------------------------------------------------
# Save helper
# ---------------------------------------------------------------------------
def save_data(park="disneyland", dtype="waits"):
    """Fetch data and persist to data/raw/YYYY/MM/DD/ directory."""
    funcs = {
        "waits": fetch_wait_times,
        "schedule": fetch_schedule,
        "live": fetch_live,
        "children": fetch_children,
        "closures": fetch_closures,
        "crowd-level": fetch_crowd_level,
        "plan-route": lambda p: plan_route(p),
    }
    if dtype not in funcs:
        print(f"Unknown data type: {dtype}. Choose from: {', '.join(funcs)}", file=sys.stderr)
        return None
    data = funcs[dtype](park)
    now = datetime.now()
    day_dir = os.path.join(DATA_DIR, now.strftime("%Y"), now.strftime("%m"), now.strftime("%d"))
    os.makedirs(day_dir, exist_ok=True)
    filename = f"{park}_{dtype}_{now.strftime('%H%M%S')}.json"
    filepath = os.path.join(day_dir, filename)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved to {filepath}")
    return filepath

# ---------------------------------------------------------------------------
# Interactive menu
# ---------------------------------------------------------------------------
def interactive_menu():
    mickey = [
        "            #####                     #####",
        "          #########                 #########",
        "         ###########               ###########",
        "        #############             #############",
        "        #############             #############",
        "        #############             #############",
        "         ###########               ###########",
        "          #########   ###########   #########",
        "           #######   #############   #######",
        "            #####   ###############   #####",
        "                  ###################",
        "                 #####################",
        "                #######################",
        "               #########################",
        "               #########################",
        "               #########################",
        "                #######################",
        "                 #####################",
        "                  ###################",
        "                    ###############",
        "                       #########",
    ]
    print("=" * 56)
    for line in mickey:
        print(line)
    print()
    print("  Disneyland Data Acquisition CLI")
    print("  Powered by Queue-Times.com & ThemeParks.wiki")
    print("=" * 56)
    print()
    print("  Parks:  disneyland (dl)  |  dca")
    print()
    print("  Commands:")
    print("    1) waits       - Current ride wait times")
    print("    2) schedule    - Park schedule / hours (with date filter)")
    print("    3) live        - Live ride/show/restaurant status")
    print("    4) children    - List all park entities")
    print("    5) closures    - Currently closed rides")
    print("    6) crowd-level - Current crowd level (1-10)")
    print("    7) plan-route       - Optimal ride route planner")
    print("    8) plan-route-multi - Cross-park day planner (DL + DCA)")
    print("    9) save             - Fetch and save data to disk")
    print("    q) quit")
    print()

    while True:
        try:
            choice = input(">> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if choice in ("q", "quit", "exit"):
            print("Exiting.")
            break

        cmd_map = {
            "1": "waits", "2": "schedule", "3": "live", "4": "children",
            "5": "closures", "6": "crowd-level",
            "7": "plan-route", "8": "plan-route-multi", "9": "save",
        }
        cmd = cmd_map.get(choice, choice)

        if cmd == "plan-route":
            # --- Park input with inline validation ---
            while True:
                park = input("  Park [disneyland]: ").strip() or "disneyland"
                if park.lower() in QUEUE_TIMES_IDS:
                    break
                valid_parks = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
                print(f"  Invalid park: '{park}'. Valid parks: {valid_parks}")

            # --- Arrive time input with inline validation ---
            while True:
                arrive = input("  Arrive time HH:MM [09:00]: ").strip() or "09:00"
                try:
                    today = datetime.now().strftime("%Y-%m-%d")
                    datetime.strptime(f"{today} {arrive}", "%Y-%m-%d %H:%M")
                    break
                except ValueError:
                    print(f"  Invalid time: '{arrive}'. Use HH:MM 24-hour format (e.g., 09:00, 14:30)")

            # --- Hours input with inline validation ---
            while True:
                hours_str = input("  Hours at park [8]: ").strip() or "8"
                try:
                    hours_val = float(hours_str)
                    if hours_val <= 0:
                        print(f"  Invalid duration: {hours_str}h. Must be greater than 0.")
                        continue
                    break
                except ValueError:
                    print(f"  Invalid duration: '{hours_str}'. Enter a number (e.g., 8, 4.5)")

            # --- Must-rides input with soft inline validation ---
            must_str = input("  Must-ride list (comma-separated, or Enter to skip): ").strip()
            must_list = [r.strip() for r in must_str.split(",") if r.strip()] if must_str else None
            if must_list:
                park_key = "disneyland" if park.lower() in ("disneyland", "dl") else park.lower()
                rides_meta = PARK_RIDES.get(park_key, {})
                for mr in must_list:
                    matched = _match_ride_name(mr, rides_meta)
                    if not matched:
                        close_matches = [k for k in rides_meta if mr.lower() in k.lower() or k.lower() in mr.lower()]
                        if close_matches:
                            print(f"  Note: '{mr}' not in database. Did you mean: {', '.join(close_matches)}?")
                        else:
                            print(f"  Note: '{mr}' not in database (will use defaults if found live)")

            try:
                result = plan_route(park, arrive, hours_val, must_list)
                if "error" in result:
                    print(f"  {result['error']}")
                else:
                    print(format_itinerary(result["itinerary"], result.get("crowd"), result.get("park_hours")))
                    try:
                        map_path = generate_route_map(result)
                        if map_path:
                            print(f"  Route map: {map_path}")
                    except Exception:
                        pass
                    if result.get("warnings"):
                        for w in result["warnings"]:
                            print(f"  Warning: {w}")
                    if result.get("closed_rides"):
                        print(f"  ({len(result['closed_rides'])} rides currently closed)")
                    print(f"  Data fetched: {result['timestamp']}")
            except Exception as e:
                print(f"  Error: {e}", file=sys.stderr)
            continue

        if cmd == "plan-route-multi":
            # --- Parks order input ---
            while True:
                parks_str = input("  Parks in order [disneyland,dca]: ").strip() or "disneyland,dca"
                parks_list = [p.strip() for p in parks_str.split(",") if p.strip()]
                if len(parks_list) < 2:
                    print("  Need at least 2 parks (e.g., disneyland,dca or dca,dl)")
                    continue
                bad = [p for p in parks_list if p.lower() not in QUEUE_TIMES_IDS]
                if bad:
                    valid_parks = ", ".join(sorted(set(QUEUE_TIMES_IDS.keys())))
                    print(f"  Invalid park(s): {', '.join(bad)}. Valid: {valid_parks}")
                    continue
                normalized = [_normalize_park(p) for p in parks_list]
                if len(set(normalized)) < len(normalized):
                    print("  Duplicate parks detected. Each park should appear only once.")
                    continue
                break

            # --- Arrive time ---
            while True:
                arrive = input("  Arrive time HH:MM [09:00]: ").strip() or "09:00"
                try:
                    today = datetime.now().strftime("%Y-%m-%d")
                    datetime.strptime(f"{today} {arrive}", "%Y-%m-%d %H:%M")
                    break
                except ValueError:
                    print(f"  Invalid time: '{arrive}'. Use HH:MM 24-hour format (e.g., 09:00, 14:30)")

            # --- Total hours ---
            while True:
                hours_str = input("  Total hours across all parks [10]: ").strip() or "10"
                try:
                    hours_val = float(hours_str)
                    if hours_val <= 0:
                        print(f"  Invalid duration: {hours_str}h. Must be greater than 0.")
                        continue
                    break
                except ValueError:
                    print(f"  Invalid duration: '{hours_str}'. Enter a number (e.g., 10, 8.5)")

            # --- Split hours ---
            split_val = None
            split_str = input(f"  Hours per park (comma-separated, or Enter for auto): ").strip()
            if split_str:
                split_parts = [s.strip() for s in split_str.split(",") if s.strip()]
                try:
                    split_val = [float(s) for s in split_parts]
                    if len(split_val) != len(parks_list):
                        print(f"  Note: Expected {len(parks_list)} values, got {len(split_val)}. Using auto-split.")
                        split_val = None
                except ValueError:
                    print("  Note: Could not parse split values. Using auto-split.")
                    split_val = None

            # --- Must-rides with park prefix ---
            must_str = input("  Must-rides (park:Ride, e.g., dl:Space Mountain,dca:Radiator Springs): ").strip()
            must_list = [r.strip() for r in must_str.split(",") if r.strip()] if must_str else None

            try:
                result = plan_route_multi(parks_list, arrive, hours_val, split_val, must_list)
                if "error" in result:
                    print(f"  {result['error']}")
                else:
                    print(format_multi_itinerary(result))
                    try:
                        map_path = generate_multi_route_map(result)
                        if map_path:
                            print(f"  Route map: {map_path}")
                    except Exception:
                        pass
                    if result.get("warnings"):
                        for w in result["warnings"]:
                            print(f"  Warning: {w}")
                    for pk, closed in result.get("closed_rides", {}).items():
                        if closed:
                            pk_name = PARK_NAMES.get(pk, pk)
                            print(f"  ({len(closed)} rides closed at {pk_name})")
                    print(f"  Data fetched: {result['timestamp']}")
            except Exception as e:
                print(f"  Error: {e}", file=sys.stderr)
            continue

        if cmd == "save":
            park = input("  Park [disneyland]: ").strip() or "disneyland"
            dtype = input("  Data type [waits]: ").strip() or "waits"
            try:
                save_data(park, dtype)
            except Exception as e:
                print(f"  Error: {e}", file=sys.stderr)
            continue

        if cmd == "schedule":
            park = input("  Park [disneyland]: ").strip() or "disneyland"
            date_input = input("  Date [today]: ").strip() or None
            target_date, date_error = parse_date_input(date_input)
            if date_error:
                print(f"  {date_error}")
                continue
            try:
                sched_data = fetch_schedule(park)
                entries = filter_schedule_by_date(sched_data, target_date)
                print(format_schedule_for_date(park, target_date, entries))
            except Exception as e:
                print(f"  Error: {e}", file=sys.stderr)
            continue

        funcs = {
            "waits": fetch_wait_times,
            "live": fetch_live,
            "children": fetch_children,
            "closures": fetch_closures,
            "crowd-level": fetch_crowd_level,
        }
        if cmd not in funcs:
            print("  Unknown command. Try a number 1-9 or a command name.")
            continue

        park = input("  Park [disneyland]: ").strip() or "disneyland"
        try:
            result = funcs[cmd](park)
            print(json.dumps(result, indent=2))
        except Exception as e:
            print(f"  Error: {e}", file=sys.stderr)

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def main():
    if len(sys.argv) < 2:
        interactive_menu()
        return

    command = sys.argv[1].lower()

    if command == "plan-route":
        park = "disneyland"
        arrive = "09:00"
        hours = 8
        must_rides = None
        validate_only = False
        i = 2
        while i < len(sys.argv):
            arg = sys.argv[i]
            if arg == "--park" and i + 1 < len(sys.argv):
                park = sys.argv[i + 1]; i += 2
            elif arg == "--arrive" and i + 1 < len(sys.argv):
                arrive = sys.argv[i + 1]; i += 2
            elif arg == "--hours" and i + 1 < len(sys.argv):
                hours = float(sys.argv[i + 1]); i += 2
            elif arg == "--must-rides" and i + 1 < len(sys.argv):
                must_rides = [r.strip() for r in sys.argv[i + 1].split(",")]
                i += 2
            elif arg == "--validate":
                validate_only = True; i += 1
            else:
                i += 1
        if validate_only:
            vresult = validate_plan_inputs(park, arrive, hours, must_rides)
            print(json.dumps(vresult, indent=2))
            sys.exit(0 if vresult["valid"] else 1)
        try:
            result = plan_route(park, arrive, hours, must_rides)
            if "error" in result:
                print(f"Error: {result['error']}", file=sys.stderr)
                sys.exit(1)
            print(json.dumps(result, indent=2))
            print(format_itinerary(result["itinerary"], result.get("crowd"), result.get("park_hours")))
            try:
                map_path = generate_route_map(result)
                if map_path:
                    print(f"Route map: {map_path}")
            except Exception:
                pass
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        return

    if command == "plan-route-multi":
        parks_arg = "disneyland,dca"
        arrive = "09:00"
        hours = 10
        split_arg = None
        must_rides = None
        validate_only = False
        i = 2
        while i < len(sys.argv):
            arg = sys.argv[i]
            if arg == "--parks" and i + 1 < len(sys.argv):
                parks_arg = sys.argv[i + 1]; i += 2
            elif arg == "--arrive" and i + 1 < len(sys.argv):
                arrive = sys.argv[i + 1]; i += 2
            elif arg == "--hours" and i + 1 < len(sys.argv):
                hours = float(sys.argv[i + 1]); i += 2
            elif arg == "--split" and i + 1 < len(sys.argv):
                split_arg = [s.strip() for s in sys.argv[i + 1].split(",")]
                i += 2
            elif arg == "--must-rides" and i + 1 < len(sys.argv):
                must_rides = [r.strip() for r in sys.argv[i + 1].split(",")]
                i += 2
            elif arg == "--validate":
                validate_only = True; i += 1
            else:
                i += 1
        parks_list = [p.strip() for p in parks_arg.split(",") if p.strip()]
        if validate_only:
            vresult = validate_multi_plan_inputs(parks_list, arrive, hours, split_arg, must_rides)
            print(json.dumps(vresult, indent=2))
            sys.exit(0 if vresult["valid"] else 1)
        try:
            result = plan_route_multi(parks_list, arrive, hours, split_arg, must_rides)
            if "error" in result:
                print(f"Error: {result['error']}", file=sys.stderr)
                sys.exit(1)
            print(json.dumps(result, indent=2))
            print(format_multi_itinerary(result))
            try:
                map_path = generate_multi_route_map(result)
                if map_path:
                    print(f"Route map: {map_path}")
            except Exception:
                pass
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        return

    park = sys.argv[2].lower() if len(sys.argv) > 2 else "disneyland"

    if command == "save":
        dtype = sys.argv[3].lower() if len(sys.argv) > 3 else "waits"
        save_data(park, dtype)
        return

    if command == "schedule":
        date_arg = " ".join(sys.argv[3:]) if len(sys.argv) > 3 else None
        target_date, date_error = parse_date_input(date_arg)
        if date_error:
            print(f"Error: {date_error}", file=sys.stderr)
            sys.exit(1)
        try:
            sched_data = fetch_schedule(park)
            entries = filter_schedule_by_date(sched_data, target_date)
            print(format_schedule_for_date(park, target_date, entries))
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        return

    funcs = {
        "waits": fetch_wait_times,
        "live": fetch_live,
        "children": fetch_children,
        "closures": fetch_closures,
        "crowd-level": fetch_crowd_level,
    }

    if command == "help":
        print(__doc__)
        return

    if command not in funcs:
        print(f"Unknown command: {command}", file=sys.stderr)
        print(f"Available: {', '.join(funcs)}, schedule, plan-route, plan-route-multi, save, help", file=sys.stderr)
        sys.exit(1)

    if park.lower() not in QUEUE_TIMES_IDS and park.lower() not in THEMEPARKS_IDS:
        print(f"Unknown park: {park}. Choose from: disneyland, dl, dca", file=sys.stderr)
        sys.exit(1)

    try:
        result = funcs[command](park)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
PYTHON_EOF

##############################################################################
# 3. Make the CLI executable (Unix-like environments)
##############################################################################
chmod +x "${PROJECT_ROOT}/src/disney_cli.py" 2>/dev/null || true

##############################################################################
# 4. Verify the CLI was created and is valid Python
##############################################################################
if python3 "${PROJECT_ROOT}/src/disney_cli.py" help > /dev/null 2>&1 ||    python "${PROJECT_ROOT}/src/disney_cli.py" help > /dev/null 2>&1; then
    echo "[init.sh] CLI created and validated: src/disney_cli.py"
else
    echo "[init.sh] WARNING: CLI created but Python validation could not run."
fi

echo "[init.sh] Initialization complete."
echo "[init.sh] Run with:  python src/disney_cli.py"
echo "[init.sh] Or interactive mode:  python src/disney_cli.py"
