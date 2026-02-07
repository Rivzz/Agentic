#!/usr/bin/env bash
# init.sh - Disneyland Data Acquisition Interface Initializer
# Creates an executable CLI that lets users perform data acquisition tasks
# (wait times, ride closures, schedules, etc.) against Disneyland Resort APIs.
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
ride closures, schedules, and live data from Disneyland Resort parks.

Data sources (free, no auth):
  - Queue-Times.com   (wait times)
  - ThemeParks.wiki    (schedules, live status, entity lists)

Usage:
  python disney_cli.py                  # interactive menu
  python disney_cli.py waits [park]     # fetch wait times
  python disney_cli.py schedule [park]  # fetch park schedule
  python disney_cli.py live [park]      # fetch live ride/show data
  python disney_cli.py children [park]  # list all child entities
  python disney_cli.py closures [park]  # show currently closed rides
  python disney_cli.py crowd-level [park] # current crowd level (1-10)
  python disney_cli.py save [park] [type] # fetch and save to data/raw/

Parks: disneyland | dl | dca
"""

import json
import os
import sys
import urllib.request
from datetime import datetime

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
        "              ####   ####",
        "             ###### ######",
        "             ###### ######",
        "              ###########",
        "            ###############",
        "            ###############",
        "             #############",
        "               #########",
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
    print("    1) waits      - Current ride wait times")
    print("    2) schedule   - Park operating schedule")
    print("    3) live       - Live ride/show/restaurant status")
    print("    4) children   - List all park entities")
    print("    5) closures   - Currently closed rides")
    print("    6) crowd-level - Current crowd level (1-10)")
    print("    7) save       - Fetch and save data to disk")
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

        cmd_map = {"1": "waits", "2": "schedule", "3": "live", "4": "children", "5": "closures", "6": "crowd-level", "7": "save"}
        cmd = cmd_map.get(choice, choice)

        if cmd == "save":
            park = input("  Park [disneyland]: ").strip() or "disneyland"
            dtype = input("  Data type [waits]: ").strip() or "waits"
            try:
                save_data(park, dtype)
            except Exception as e:
                print(f"  Error: {e}", file=sys.stderr)
            continue

        funcs = {
            "waits": fetch_wait_times,
            "schedule": fetch_schedule,
            "live": fetch_live,
            "children": fetch_children,
            "closures": fetch_closures,
            "crowd-level": fetch_crowd_level,
        }
        if cmd not in funcs:
            print("  Unknown command. Try a number 1-7 or a command name.")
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
    park = sys.argv[2].lower() if len(sys.argv) > 2 else "disneyland"

    if command == "save":
        dtype = sys.argv[3].lower() if len(sys.argv) > 3 else "waits"
        save_data(park, dtype)
        return

    funcs = {
        "waits": fetch_wait_times,
        "schedule": fetch_schedule,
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
        print(f"Available: {', '.join(funcs)}, save, help", file=sys.stderr)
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
if python3 "${PROJECT_ROOT}/src/disney_cli.py" help > /dev/null 2>&1 || \
   python "${PROJECT_ROOT}/src/disney_cli.py" help > /dev/null 2>&1; then
    echo "[init.sh] CLI created and validated: src/disney_cli.py"
else
    echo "[init.sh] WARNING: CLI created but Python validation could not run."
fi

echo "[init.sh] Initialization complete."
echo "[init.sh] Run with:  python src/disney_cli.py"
echo "[init.sh] Or interactive mode:  python src/disney_cli.py"
