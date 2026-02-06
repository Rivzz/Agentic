---
name: disney-data
description: Acquire raw Disneyland/DCA wait times and schedule data from free public APIs (Queue-Times.com + ThemeParks.wiki). Returns validated JSON. No auth, no dependencies beyond Python stdlib.
argument-hint: "<park> <data-type> — park: disneyland|dl|dca — data-type: waits|schedule|live|children"
allowed-tools:
  - Bash
  - Read
  - Write
---

# Disney Data Acquisition

Fetch raw JSON from two free, public, no-auth APIs for Disneyland Resort parks.

## API Reference

### Queue-Times.com — Wait Times
| Park | ID | Endpoint |
|------|-----|----------|
| Disneyland | 16 | `https://queue-times.com/parks/16/queue_times.json` |
| DCA | 17 | `https://queue-times.com/parks/17/queue_times.json` |

Response shape: `{ lands: [{ id, name, rides: [{ id, name, is_open, wait_time, last_updated }] }] }`

Attribution required: **Powered by Queue-Times.com**

### ThemeParks.wiki — Schedules + Live Data
| Park | Entity ID |
|------|-----------|
| Disneyland | `7340550b-c14d-4def-80bb-acdb51d49a66` |
| DCA | `832fcd51-ea19-4e77-85c7-75d5843b127c` |

Endpoints (replace `{id}` with entity ID):
- **Schedule:** `https://api.themeparks.wiki/v1/entity/{id}/schedule`
- **Live:** `https://api.themeparks.wiki/v1/entity/{id}/live`
- **Children:** `https://api.themeparks.wiki/v1/entity/{id}/children`

Schedule response shape: `{ schedule: [{ date, type, openingTime, closingTime }] }`
Live response shape: `{ liveData: [{ id, name, entityType, status, queue: { STANDBY: { waitTime } } }] }`
Children response shape: `{ children: [{ id, name, entityType }] }`

## Usage

Parse the user's argument to determine `<park>` and `<data-type>`, then run the Python snippet below via Bash. Print the raw JSON to stdout.

If no data-type is specified, default to `waits`. If no park is specified, default to `disneyland`.

## Python Snippet

Run this inline with `python -c "..."` or write to a temp file and execute.

```python
import urllib.request
import json
import sys

QUEUE_TIMES_IDS = {"disneyland": 16, "dl": 16, "dca": 17}
THEMEPARKS_IDS = {
    "disneyland": "7340550b-c14d-4def-80bb-acdb51d49a66",
    "dl": "7340550b-c14d-4def-80bb-acdb51d49a66",
    "dca": "832fcd51-ea19-4e77-85c7-75d5843b127c",
}

def fetch_json(url):
    """Fetch URL and return parsed JSON. Raises on HTTP error or invalid JSON."""
    req = urllib.request.Request(url, headers={"User-Agent": "DisneyDataSkill/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status} from {url}")
        data = json.loads(resp.read().decode())
    return data

def fetch_wait_times(park="disneyland"):
    """Fetch ride wait times from Queue-Times.com."""
    park_id = QUEUE_TIMES_IDS[park.lower()]
    url = f"https://queue-times.com/parks/{park_id}/queue_times.json"
    data = fetch_json(url)
    if "lands" not in data:
        raise ValueError("Response missing 'lands' key")
    return data

def fetch_schedule(park="disneyland"):
    """Fetch park schedule from ThemeParks.wiki."""
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/schedule"
    data = fetch_json(url)
    if "schedule" not in data:
        raise ValueError("Response missing 'schedule' key")
    return data

def fetch_live(park="disneyland"):
    """Fetch live ride/show/restaurant data from ThemeParks.wiki."""
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/live"
    data = fetch_json(url)
    if "liveData" not in data:
        raise ValueError("Response missing 'liveData' key")
    return data

def fetch_children(park="disneyland"):
    """Fetch list of all child entities (rides, shows, restaurants) from ThemeParks.wiki."""
    entity_id = THEMEPARKS_IDS[park.lower()]
    url = f"https://api.themeparks.wiki/v1/entity/{entity_id}/children"
    data = fetch_json(url)
    if "children" not in data:
        raise ValueError("Response missing 'children' key")
    return data

if __name__ == "__main__":
    park = sys.argv[1] if len(sys.argv) > 1 else "disneyland"
    dtype = sys.argv[2] if len(sys.argv) > 2 else "waits"
    funcs = {
        "waits": fetch_wait_times,
        "schedule": fetch_schedule,
        "live": fetch_live,
        "children": fetch_children,
    }
    if dtype not in funcs:
        print(f"Unknown data type: {dtype}. Choose from: {', '.join(funcs)}", file=sys.stderr)
        sys.exit(1)
    if park.lower() not in QUEUE_TIMES_IDS and park.lower() not in THEMEPARKS_IDS:
        print(f"Unknown park: {park}. Choose from: disneyland, dl, dca", file=sys.stderr)
        sys.exit(1)
    result = funcs[dtype](park)
    print(json.dumps(result, indent=2))
```

## Data Attribution
- Wait time data: **Powered by [Queue-Times.com](https://queue-times.com)**
- Schedule/live data: **Powered by [ThemeParks.wiki](https://themeparks.wiki)**
