---
name: disney-data
description: Acquire raw Disneyland/DCA wait times and schedule data from free public APIs (Queue-Times.com + ThemeParks.wiki). Returns validated JSON. No auth, no dependencies beyond Python stdlib.
---

# Disney Data Acquisition

Fetch raw JSON from two free, public, no-auth APIs for Disneyland Resort parks.

## Invocation Examples

/disney-data -> Defaults to Disneyland wait times

/disney-data dca schedule -> DCA schedule

/disney-data dl live -> Disneyland live data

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

### API usages

Queue-Times.com data updates approximately every 5 minutes

Queue-Times.com is used for schedule and live data

ThemeParks.wiki is used for children requests

## When API fails

Report which API returned an error, suggesting the user try again in a few minutes.

## Usage

Parse the user's argument to determine `<park>` and `<data-type>`, then run the Python snippet below via Bash. Print the raw JSON to stdout.

If no data-type is specified, default to `waits`. If no park is specified, default to `disneyland`.

## Python Execution

Corresponding fetch skills for API data acquisition are found in fetch.py. Run this file for executions when needed.

## Data Attribution

- Wait time data: **Powered by [Queue-Times.com](https://queue-times.com)**
- Schedule/live data: **Powered by [ThemeParks.wiki](https://themeparks.wiki)**
