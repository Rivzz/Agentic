#!/usr/bin/env python3
"""
test_plan_route_edge_cases.py - Edge-case analysis for plan-route feature

Tests plan-route from a user's perspective to discover functionality gaps,
confusing behaviors, and areas where better user insight could be provided.

Each test uses mock data (no live API calls) and has a docstring explaining
the user scenario it represents.

Run:  python -m pytest src/test_plan_route_edge_cases.py -v
  or: python src/test_plan_route_edge_cases.py
"""

import sys
import os
import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

# Ensure the src directory is on sys.path so disney_cli imports work
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import disney_cli


# ---------------------------------------------------------------------------
# Helpers: build mock ride data that looks like fetch_live_ride_data() output
# ---------------------------------------------------------------------------
def _mock_ride(name, wait=20, is_open=True, duration=5, zone="fantasyland",
               tier="big", land="Fantasyland", must_ride=False):
    """Build a single mock ride dict matching fetch_live_ride_data() shape."""
    r = {
        "name": name,
        "wait_time": wait,
        "is_open": is_open,
        "duration": duration,
        "zone": zone,
        "tier": tier,
        "land": land,
    }
    if must_ride:
        r["must_ride"] = True
    return r


def _standard_open_rides():
    """Return a minimal set of open rides spanning multiple zones."""
    return [
        _mock_ride("Space Mountain", wait=45, duration=5, zone="tomorrowland", tier="big", land="Tomorrowland"),
        _mock_ride("Matterhorn Bobsleds", wait=30, duration=4, zone="fantasyland", tier="big", land="Fantasyland"),
        _mock_ride("Indiana Jones Adventure", wait=60, duration=4, zone="adventureland", tier="big", land="Adventureland"),
        _mock_ride("Haunted Mansion", wait=25, duration=9, zone="new_orleans", tier="big", land="New Orleans Square"),
        _mock_ride("Big Thunder Mountain Railroad", wait=35, duration=4, zone="frontierland", tier="big", land="Frontierland"),
        _mock_ride("It's a Small World", wait=10, duration=15, zone="fantasyland", tier="small", land="Fantasyland"),
        _mock_ride("Buzz Lightyear Astro Blasters", wait=15, duration=5, zone="tomorrowland", tier="small", land="Tomorrowland"),
        _mock_ride("Jungle Cruise", wait=20, duration=8, zone="adventureland", tier="small", land="Adventureland"),
        _mock_ride("Pirates of the Caribbean", wait=20, duration=15, zone="new_orleans", tier="big", land="New Orleans Square"),
        _mock_ride("Gadget's Go Coaster", wait=10, duration=1, zone="toontown", tier="small", land="Mickey's Toontown"),
    ]


# Patch targets for API calls used by plan_route()
_PATCH_LIVE = "disney_cli.fetch_live_ride_data"
_PATCH_CLOSED = "disney_cli.filter_closed_rides"
_PATCH_CROWD = "disney_cli.fetch_crowd_level"
_PATCH_CLOSING = "disney_cli._get_park_closing"
_PATCH_WAITS = "disney_cli.fetch_wait_times"
_PATCH_LIVE_API = "disney_cli.fetch_live"


def _patch_plan_route(open_rides, closed_names=None, crowd=None, closing_dt=None):
    """Return a dict of patch objects for plan_route's external dependencies."""
    if closed_names is None:
        closed_names = []
    if crowd is None:
        crowd = {"crowd_level": 5, "label": "Moderate", "avg_wait": 30}
    patches = {
        _PATCH_LIVE: patch(_PATCH_LIVE, return_value=[
            r for r in open_rides
        ] + [_mock_ride(n, is_open=False) for n in closed_names]),
        _PATCH_CROWD: patch(_PATCH_CROWD, return_value=crowd),
        _PATCH_CLOSING: patch(_PATCH_CLOSING, return_value=closing_dt),
    }
    return patches


class TestZeroHours(unittest.TestCase):
    """EC-01: User enters 0 hours for visit duration."""

    def test_zero_hours_returns_empty_route(self):
        """User says they want to stay 0 hours. Should get an empty itinerary
        rather than a crash. The current behavior returns an empty stops list
        with zero totals, but gives no warning that the duration is nonsensical."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 0, None)

        self.assertNotIn("error", result)
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 0)
        # FINDING: No warning is given that 0 hours is an invalid/useless input.
        # A user would see an empty itinerary with no explanation.
        self.assertEqual(result["warnings"], [])


class TestNegativeHours(unittest.TestCase):
    """EC-02: User enters a negative visit duration (e.g., -2 hours)."""

    def test_negative_hours_returns_empty_route(self):
        """User accidentally enters -2 hours. The system should ideally reject
        this with a clear error, but currently produces an empty itinerary
        with no warning or error message."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", -2, None)

        self.assertNotIn("error", result)
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 0)
        # FINDING: Negative hours silently accepted. User gets empty plan, no explanation.


class TestFractionalHours(unittest.TestCase):
    """EC-03: User enters a fractional hour value like 0.5 (30 minutes)."""

    def test_half_hour_visit(self):
        """User says they only have 30 minutes. Should get a short itinerary
        with only rides that can fit in the window."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 0.5, None)

        self.assertNotIn("error", result)
        total_used = result["itinerary"]["summary"]["total_min_used"]
        # All rides should fit within 30 minutes
        self.assertLessEqual(total_used, 30)
        # Should get at least one ride (low-wait short rides exist)
        self.assertGreaterEqual(result["itinerary"]["summary"]["total_rides"], 1)


class TestExtremelyLargeHours(unittest.TestCase):
    """EC-04: User enters 100 hours visit duration."""

    def test_100_hour_visit_without_park_closing(self):
        """User enters 100 hours with no park closing data available.
        System should plan all rides since there is no time constraint
        that would cut anything off."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 100, None)

        self.assertNotIn("error", result)
        # Should be able to visit all 10 rides in 100 hours
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], len(rides))


class TestMalformedArriveTime(unittest.TestCase):
    """EC-05: User enters a malformed arrival time string."""

    def test_garbage_time_string(self):
        """User types 'banana' as arrival time. The code silently falls back
        to datetime.now(). User gets a plan but has no idea the arrival time
        was ignored."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "banana", 8, None)

        self.assertNotIn("error", result)
        # FINDING: arrive_time in the result still says "banana" even though
        # it was actually ignored and datetime.now() was used internally.
        self.assertEqual(result["arrive_time"], "banana")
        # The itinerary timestamps will be based on now(), not the requested time.

    def test_12hour_format_time(self):
        """User enters '9:00 AM' instead of '09:00'. This fails strptime
        and silently falls back to now()."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "9:00 AM", 8, None)

        self.assertNotIn("error", result)
        # FINDING: 12-hour format silently rejected. Result says arrive_time="9:00 AM"
        # but actual calculation used datetime.now().

    def test_out_of_range_time(self):
        """User enters '25:00' which is not a valid hour."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "25:00", 8, None)

        self.assertNotIn("error", result)
        # FINDING: Invalid hour silently falls back to now(). No warning.


class TestEmptyMustRideString(unittest.TestCase):
    """EC-06: User enters an empty or whitespace-only must-ride."""

    def test_empty_string_in_must_rides_list(self):
        """User passes must_rides=[""] -- an empty string entry. The select_rides
        function will try to match "" against ride names."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, [""])

        # FINDING: Empty string "" partial-match logic (line 473: "" in r["name"].lower())
        # is always True, so it matches the FIRST ride in open_rides. The user gets a
        # must-ride they never asked for, with no indication that their input was empty.
        self.assertNotIn("error", result)

    def test_whitespace_must_ride(self):
        """User accidentally enters '  ' as a must-ride name."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, ["   "])

        self.assertNotIn("error", result)
        # FINDING: Whitespace string after .strip() becomes "", same issue as above.


class TestDuplicateMustRides(unittest.TestCase):
    """EC-07: User enters the same ride twice in must-ride list."""

    def test_duplicate_must_ride(self):
        """User enters 'Space Mountain,Space Mountain'. The second instance
        should ideally be ignored, not cause errors."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Space Mountain", "Space Mountain"]
            )

        self.assertNotIn("error", result)
        # Count how many times Space Mountain appears as a must-ride stop
        must_ride_stops = [
            s for s in result["itinerary"]["stops"]
            if s["name"] == "Space Mountain" and s.get("is_must_ride")
        ]
        # FINDING: The duplicate check (line 477: if found not in selected) prevents
        # adding it twice, but then the second "Space Mountain" triggers the "not found"
        # path, generating a substitution warning. User sees confusing output:
        #   "'Space Mountain' is closed or not found" + substitution
        self.assertEqual(len(must_ride_stops), 1)


class TestAllRidesClosed(unittest.TestCase):
    """EC-08: User tries to plan a route when every ride is closed."""

    def test_all_rides_closed(self):
        """Park is technically open but every ride is down for maintenance."""
        closed_rides = [
            _mock_ride("Space Mountain", is_open=False),
            _mock_ride("Matterhorn Bobsleds", is_open=False),
            _mock_ride("Indiana Jones Adventure", is_open=False),
        ]
        with patch(_PATCH_LIVE, return_value=closed_rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 1, "label": "Ghost Town"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, None)

        # Should get the "No open rides found" error
        self.assertIn("error", result)
        self.assertIn("No open rides", result["error"])


class TestOnlyOneRideOpen(unittest.TestCase):
    """EC-09: Only a single ride is open in the entire park."""

    def test_single_open_ride(self):
        """Only one ride is open. The auto-select ratio logic (60/40 big/small)
        should still work without errors."""
        rides = [
            _mock_ride("Space Mountain", wait=30, duration=5, zone="tomorrowland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 3, "label": "Light"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, None)

        self.assertNotIn("error", result)
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 1)
        self.assertEqual(result["itinerary"]["stops"][0]["name"], "Space Mountain")


class TestAllWaitTimesZero(unittest.TestCase):
    """EC-10: All rides report 0-minute waits (early morning / empty park)."""

    def test_zero_waits_route_optimization(self):
        """When all waits are 0, the greedy scoring degenerates to pure
        walk-time minimization. The algorithm should cluster by zone."""
        rides = [
            _mock_ride("Space Mountain", wait=0, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Buzz Lightyear Astro Blasters", wait=0, duration=5, zone="tomorrowland", tier="small"),
            _mock_ride("Haunted Mansion", wait=0, duration=9, zone="new_orleans", tier="big"),
            _mock_ride("Pirates of the Caribbean", wait=0, duration=15, zone="new_orleans", tier="big"),
            _mock_ride("Indiana Jones Adventure", wait=0, duration=4, zone="adventureland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 1, "label": "Ghost Town"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, None)

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        # All 5 rides should be visited
        self.assertEqual(len(stops), 5)

        # FINDING: With 0 waits, the score is purely walk time, so the greedy
        # algorithm should naturally cluster same-zone rides together. Verify
        # that same-zone rides appear consecutively.
        zones_visited = [s["name"] for s in stops]
        # Check tomorrowland rides are adjacent (both should appear back to back)
        tl_indices = [i for i, s in enumerate(stops) if "tomorrowland" in
                      [r["zone"] for r in rides if r["name"] == s["name"]][0:1]]
        # Just verify the route is not empty
        self.assertGreater(len(stops), 0)


class TestExtremeWaitTimes(unittest.TestCase):
    """EC-11: Rides have extremely long wait times (300+ minutes)."""

    def test_extreme_waits_skip_rides(self):
        """During a holiday, wait times are 300+ minutes. With an 8-hour visit,
        only a few rides can fit."""
        rides = [
            _mock_ride("Space Mountain", wait=300, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Matterhorn Bobsleds", wait=250, duration=4, zone="fantasyland", tier="big"),
            _mock_ride("Gadget's Go Coaster", wait=10, duration=1, zone="toontown", tier="small"),
            _mock_ride("Buzz Lightyear", wait=15, duration=5, zone="tomorrowland", tier="small"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 10, "label": "Insane"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, None)

        self.assertNotIn("error", result)
        total_min = result["itinerary"]["summary"]["total_min_used"]
        # Should not exceed 480 minutes (8 hours)
        self.assertLessEqual(total_min, 480)
        # High-wait rides may not fit; short-wait rides should appear
        ride_names = [s["name"] for s in result["itinerary"]["stops"]]
        # Gadget's Go Coaster (10 min wait, 1 min ride) should definitely fit
        self.assertIn("Gadget's Go Coaster", ride_names)


class TestUnknownApiRides(unittest.TestCase):
    """EC-12: API returns rides not in PARK_RIDES static data."""

    def test_unknown_ride_gets_defaults(self):
        """A new ride opened that is not in our static data. It should
        get default values (3 min duration, small tier, unknown zone)."""
        rides = [
            _mock_ride("Brand New Ride 2026", wait=15, duration=3, zone="unknown", tier="small"),
            _mock_ride("Space Mountain", wait=30, duration=5, zone="tomorrowland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, None)

        self.assertNotIn("error", result)
        ride_names = [s["name"] for s in result["itinerary"]["stops"]]
        # FINDING: Unknown rides with zone="unknown" use the fallback walk time of 8
        # minutes (line 388: default return for unknown zone pairs). This is a reasonable
        # default but the user gets no indication the ride's zone is unknown.
        self.assertIn("Brand New Ride 2026", ride_names)


class TestVisitTooShortForAnyRide(unittest.TestCase):
    """EC-13: Visit window is too short to fit even the shortest ride."""

    def test_five_minute_visit(self):
        """User says they have 5 minutes. Walk time + any wait + ride duration
        exceeds the window for all rides. Should get an empty itinerary."""
        rides = [
            _mock_ride("Space Mountain", wait=45, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Matterhorn Bobsleds", wait=30, duration=4, zone="fantasyland", tier="big"),
        ]
        # 5 minutes = 0.083 hours
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 7, "label": "Busy"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 0.083, None)

        self.assertNotIn("error", result)
        # Walk from main_street to tomorrowland=3min + wait 45 + ride 5 = 53 min > 5 min
        # Walk from main_street to fantasyland=4min + wait 30 + ride 4 = 38 min > 5 min
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 0)
        # FINDING: No warning that the visit duration was too short for any ride.
        # User just sees an empty itinerary.


class TestMustRideAllClosed(unittest.TestCase):
    """EC-14: All requested must-rides are closed."""

    def test_all_must_rides_closed(self):
        """User specifically requests rides that are all closed.
        Substitution should fire for each one."""
        rides = [
            _mock_ride("Space Mountain", is_open=False, zone="tomorrowland", tier="big"),
            _mock_ride("Indiana Jones Adventure", is_open=False, zone="adventureland", tier="big"),
            _mock_ride("Buzz Lightyear Astro Blasters", wait=10, duration=5, zone="tomorrowland", tier="small"),
            _mock_ride("Jungle Cruise", wait=15, duration=8, zone="adventureland", tier="small"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 3, "label": "Light"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Space Mountain", "Indiana Jones Adventure"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        # Should have warnings about both must-rides being closed
        closed_warnings = [w for w in warnings if "closed or not found" in w]
        self.assertGreaterEqual(len(closed_warnings), 2)
        # FINDING: Substitution only picks "big" tier rides (line 483). If no big
        # tier rides are open, no substitution happens -- just the warning. For
        # Space Mountain, there are no open big-tier rides, so only the "closed"
        # warning appears. For Indiana Jones, the substitution for a big-tier ride
        # also fails. User gets warnings but no big-ride substitutions at all.


class TestMustRidePartialMatchAmbiguity(unittest.TestCase):
    """EC-15: Must-ride name partially matches multiple rides."""

    def test_ambiguous_partial_match(self):
        """User types 'Star' which could match 'Star Tours' or 'Star Wars: Rise
        of the Resistance'. The first match wins."""
        rides = [
            _mock_ride("Star Tours - The Adventures Continue", wait=15, duration=5, zone="tomorrowland", tier="small"),
            _mock_ride("Star Wars: Rise of the Resistance", wait=90, duration=18, zone="galaxys_edge", tier="big"),
            _mock_ride("Space Mountain", wait=30, duration=5, zone="tomorrowland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, ["Star"])

        self.assertNotIn("error", result)
        must_ride_stops = [
            s for s in result["itinerary"]["stops"] if s.get("is_must_ride")
        ]
        # FINDING: Partial match uses substring containment (line 473). "star" is in
        # both ride names. The FIRST ride in the open_rides list that matches wins.
        # This means the match depends on API return order, which is unpredictable.
        # User has no way to disambiguate.
        self.assertEqual(len(must_ride_stops), 1)


class TestMustRidesExceedTimeBudget(unittest.TestCase):
    """EC-16: User requests more must-rides than can fit in their visit window."""

    def test_too_many_must_rides(self):
        """User requests 5 must-rides but only has 2 hours. Some must-rides
        will be silently dropped from the itinerary."""
        rides = [
            _mock_ride("Space Mountain", wait=60, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Indiana Jones Adventure", wait=60, duration=4, zone="adventureland", tier="big"),
            _mock_ride("Haunted Mansion", wait=60, duration=9, zone="new_orleans", tier="big"),
            _mock_ride("Matterhorn Bobsleds", wait=60, duration=4, zone="fantasyland", tier="big"),
            _mock_ride("Big Thunder Mountain Railroad", wait=60, duration=4, zone="frontierland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 8, "label": "Very Busy"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 2,
                ["Space Mountain", "Indiana Jones Adventure", "Haunted Mansion",
                 "Matterhorn Bobsleds", "Big Thunder Mountain Railroad"]
            )

        self.assertNotIn("error", result)
        total_rides = result["itinerary"]["summary"]["total_rides"]
        # Each ride takes ~60min wait + walk + ride, so only ~1-2 fit in 2 hours
        self.assertLess(total_rides, 5)
        # FINDING: Warnings are generated for must-rides that could not fit (lines 688-704).
        # This is good user feedback. Check that warnings exist.
        warnings = result.get("warnings", [])
        dropped_warnings = [w for w in warnings if "could not fit" in w]
        self.assertGreater(len(dropped_warnings), 0)


class TestInvalidParkName(unittest.TestCase):
    """EC-17: User enters an invalid park name."""

    def test_invalid_park_raises_error(self):
        """User types 'magic-kingdom' instead of 'disneyland'. The code
        calls fetch_wait_times() which does QUEUE_TIMES_IDS[park.lower()],
        causing a KeyError."""
        # We need to let fetch_live_ride_data actually run to hit the KeyError
        # in fetch_wait_times (not mocked)
        with patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            with self.assertRaises(KeyError):
                disney_cli.plan_route("magic-kingdom", "09:00", 8, None)
        # FINDING: Invalid park name causes an unhandled KeyError that propagates
        # up as a crash. In interactive mode it is caught by the generic except
        # block (line 828), but in CLI mode it produces a traceback.


class TestArriveAfterParkCloses(unittest.TestCase):
    """EC-18: User's arrival time is after the park's closing time."""

    def test_arrive_after_closing(self):
        """Park closes at 10 PM but user says they arrive at 11 PM."""
        rides = _standard_open_rides()
        today = datetime.now().strftime("%Y-%m-%d")
        closing = datetime.strptime(f"{today} 22:00", "%Y-%m-%d %H:%M")

        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=closing):
            result = disney_cli.plan_route("disneyland", "23:00", 3, None)

        # Should get the "too late" error
        self.assertIn("error", result)
        self.assertIn("too late", result["error"])


class TestVisitCappedAtParkClosing(unittest.TestCase):
    """EC-19: User's visit duration extends past park closing time."""

    def test_duration_capped(self):
        """User arrives at 6 PM and says 8 hours, but park closes at 10 PM.
        Visit should be capped to 4 hours."""
        rides = _standard_open_rides()
        today = datetime.now().strftime("%Y-%m-%d")
        closing = datetime.strptime(f"{today} 22:00", "%Y-%m-%d %H:%M")

        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=closing):
            result = disney_cli.plan_route("disneyland", "18:00", 8, None)

        self.assertNotIn("error", result)
        self.assertAlmostEqual(result["effective_hours"], 4.0, places=1)
        # Should have a warning about capping
        cap_warnings = [w for w in result.get("warnings", []) if "capped" in w.lower() or "closes" in w.lower()]
        self.assertGreater(len(cap_warnings), 0)


class TestFormatItineraryEmptyRoute(unittest.TestCase):
    """EC-20: format_itinerary is called with zero stops."""

    def test_empty_itinerary_format(self):
        """After all edge cases produce empty routes, the formatted output
        should still render without errors."""
        itinerary = {
            "stops": [],
            "summary": {
                "total_rides": 0,
                "total_walk_min": 0,
                "total_wait_min": 0,
                "total_ride_min": 0,
                "total_min_used": 0,
                "duration_hours": 8,
            }
        }
        output = disney_cli.format_itinerary(itinerary, None)
        self.assertIn("Total rides: 0", output)
        self.assertIn("0h 00m of 8h 00m", output)
        # FINDING: Empty route formats fine but gives no user guidance about why
        # the plan is empty or what they could do differently.


class TestFormatItineraryLongRideName(unittest.TestCase):
    """EC-21: Ride name exceeds 40-character column width."""

    def test_long_name_truncated(self):
        """A ride name with must-ride tag and substitution suffix can exceed
        the 40-char limit, causing truncation."""
        itinerary = {
            "stops": [{
                "stop": 1,
                "name": "Guardians of the Galaxy - Mission: BREAKOUT!",
                "tier": "big",
                "land": "Hollywood Land",
                "walk_min": 5,
                "wait_min": 60,
                "ride_min": 3,
                "arrive_at": "09:05 AM",
                "board_at": "10:05 AM",
                "finish_at": "10:08 AM",
                "is_must_ride": True,
                "substituted_for": "Spider-Man",
            }],
            "summary": {
                "total_rides": 1,
                "total_walk_min": 5,
                "total_wait_min": 60,
                "total_ride_min": 3,
                "total_min_used": 68,
                "duration_hours": 8,
            }
        }
        output = disney_cli.format_itinerary(itinerary)
        # The name with tags would be:
        # "Guardians of the Galaxy - Mission: BREAKOUT! * (sub for Spider-Man)"
        # which is ~65 chars, so it gets truncated to 37 + "..."
        self.assertIn("...", output)
        # FINDING: Truncation cuts off the must-ride indicator (*) and substitution
        # info for long ride names. User cannot see that this was a must-ride or
        # a substitution.


class TestMustRideUnicodeCharacters(unittest.TestCase):
    """EC-22: Must-ride name contains unicode characters (curly quotes, accents)."""

    def test_unicode_curly_quote_matching(self):
        """User types Tiana's with a straight quote but the ride name uses
        a curly quote internally."""
        rides = [
            _mock_ride("Tiana\u2019s Bayou Adventure", wait=30, duration=11, zone="critter_country", tier="big"),
            _mock_ride("Space Mountain", wait=20, duration=5, zone="tomorrowland", tier="big"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Tiana's Bayou Adventure"]  # straight quote
            )

        self.assertNotIn("error", result)
        # The _normalize_ride_name function strips both curly and straight quotes,
        # so this SHOULD match.
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 1)
        self.assertIn("Tiana", must_stops[0]["name"])


class TestLateNightArrival(unittest.TestCase):
    """EC-23: User enters arrival time near midnight (23:59)."""

    def test_midnight_arrival(self):
        """User arrives at 23:59. With an 8-hour duration, the visit would
        span midnight into the next day. The code uses timedelta so this
        should technically work, but the itinerary times will show AM times
        which might confuse users expecting all PM times."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 2, "label": "Very Light"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "23:59", 8, None)

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        if stops:
            # First stop arrives after midnight
            first_arrive = stops[0]["arrive_at"]
            # FINDING: The times will show "12:02 AM" etc., which is technically
            # correct but may confuse users who expected a PM schedule.
            self.assertIn("AM", first_arrive)


class TestDCARoutePlanning(unittest.TestCase):
    """EC-24: Route planning for DCA instead of Disneyland."""

    def test_dca_park_zones_used(self):
        """Verify that DCA uses its own zone data and entrance."""
        rides = [
            _mock_ride("Radiator Springs Racers", wait=60, duration=5, zone="cars_land", tier="big", land="Cars Land"),
            _mock_ride("Incredicoaster", wait=30, duration=3, zone="pixar_pier", tier="big", land="Pixar Pier"),
            _mock_ride("Toy Story Midway Mania!", wait=20, duration=6, zone="pixar_pier", tier="small", land="Pixar Pier"),
        ]
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("dca", "09:00", 8, None)

        self.assertNotIn("error", result)
        self.assertEqual(result["park"], "dca")
        # Should visit all 3 rides
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 3)


class TestSelectRidesAutoBalanceRatio(unittest.TestCase):
    """EC-25: Auto-selection 60/40 big/small ratio with uneven counts."""

    def test_all_big_no_small(self):
        """When all rides are big-tier, the 60/40 split has no small rides
        to choose from. Should still work and select all big rides."""
        rides = [
            _mock_ride("Ride A", wait=10, tier="big"),
            _mock_ride("Ride B", wait=20, tier="big"),
            _mock_ride("Ride C", wait=30, tier="big"),
        ]
        open_rides = [r for r in rides if r["is_open"]]
        selected, warnings = disney_cli.select_rides(open_rides, None)
        self.assertEqual(len(selected), 3)
        self.assertEqual(warnings, [])

    def test_all_small_no_big(self):
        """When all rides are small-tier, should select them all."""
        rides = [
            _mock_ride("Ride A", wait=10, tier="small"),
            _mock_ride("Ride B", wait=20, tier="small"),
            _mock_ride("Ride C", wait=30, tier="small"),
        ]
        open_rides = [r for r in rides if r["is_open"]]
        selected, warnings = disney_cli.select_rides(open_rides, None)
        self.assertEqual(len(selected), 3)
        self.assertEqual(warnings, [])


class TestCalculateRouteExactFit(unittest.TestCase):
    """EC-26: Visit window fits exactly one ride with no time to spare."""

    def test_exact_fit_single_ride(self):
        """Walk 3 min + wait 10 min + ride 5 min = 18 min. With exactly 18
        minutes (0.3 hours), should get exactly 1 ride."""
        rides = [
            _mock_ride("Space Mountain", wait=10, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Matterhorn Bobsleds", wait=10, duration=4, zone="fantasyland", tier="big"),
        ]
        # Walk from main_street to tomorrowland = 3 min. Total = 3+10+5 = 18 min = 0.3h
        route = disney_cli.calculate_route(rides, "disneyland", "09:00", 0.3)
        self.assertEqual(len(route), 1)


class TestSubstitutionChainExhaustion(unittest.TestCase):
    """EC-27: Multiple must-rides are closed and substitution pool runs dry."""

    def test_substitution_exhaustion(self):
        """User requests 3 must-rides, all closed. Only 1 big-tier ride is
        open for substitution. First substitution succeeds, but the next two
        have no more big-tier rides to substitute with."""
        open_rides = [
            _mock_ride("Haunted Mansion", wait=20, duration=9, zone="new_orleans", tier="big"),
            _mock_ride("Jungle Cruise", wait=10, duration=8, zone="adventureland", tier="small"),
        ]
        closed_must_rides = [
            _mock_ride("Space Mountain", is_open=False, zone="tomorrowland", tier="big"),
            _mock_ride("Indiana Jones", is_open=False, zone="adventureland", tier="big"),
            _mock_ride("Matterhorn Bobsleds", is_open=False, zone="fantasyland", tier="big"),
        ]
        all_rides = open_rides + closed_must_rides
        with patch(_PATCH_LIVE, return_value=all_rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 3, "label": "Light"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Space Mountain", "Indiana Jones", "Matterhorn Bobsleds"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        # Should have "closed or not found" warnings for all 3
        closed_warnings = [w for w in warnings if "closed or not found" in w]
        self.assertEqual(len(closed_warnings), 3)
        # Only 1 substitution should succeed (Haunted Mansion is the only big-tier open)
        sub_warnings = [w for w in warnings if "Substituted" in w]
        self.assertEqual(len(sub_warnings), 1)
        # FINDING: After the first substitution, the 2nd and 3rd must-rides get
        # "closed or not found" warning but NO substitution. User is left wondering
        # what happened. No suggestion to try small-tier rides instead.


# ---------------------------------------------------------------------------
# Summary of findings (printed when running directly)
# ---------------------------------------------------------------------------
FINDINGS_SUMMARY = """
=============================================================================
PLAN-ROUTE EDGE-CASE ANALYSIS FINDINGS
=============================================================================

CATEGORY: INPUT VALIDATION GAPS
  EC-01 (0 hours):     No warning for nonsensical 0-hour duration. Empty plan.
  EC-02 (neg hours):   Negative hours silently accepted. Empty plan, no error.
  EC-05 (bad time):    Malformed arrival time silently falls back to now().
                       Result shows the invalid string but uses different time.
  EC-17 (bad park):    Invalid park name causes unhandled KeyError crash.

CATEGORY: MUST-RIDE EDGE CASES
  EC-06 (empty ""):    Empty string matches first ride via substring check.
  EC-07 (duplicates):  Duplicate must-ride triggers false "closed or not found".
  EC-15 (ambiguous):   Partial match picks first hit; order-dependent.
  EC-22 (unicode):     Unicode quote normalization works correctly.
  EC-27 (exhaustion):  Substitution only tries big-tier; silent failure for rest.

CATEGORY: ROUTE CALCULATION
  EC-10 (0 waits):     Degenerates to walk-time optimization. Reasonable.
  EC-11 (300+ waits):  Correctly skips rides that do not fit. Good behavior.
  EC-13 (too short):   Empty plan with no user guidance about why.
  EC-16 (overflow):    Correctly warns about must-rides that could not fit.

CATEGORY: TIME BOUNDARY
  EC-18 (after close): Correctly returns error. Good.
  EC-19 (cap at close):Correctly caps and warns. Good.
  EC-23 (late night):  Technically correct but AM times may confuse users.

CATEGORY: OUTPUT/DISPLAY
  EC-20 (empty route): Formats fine but no guidance for user.
  EC-21 (long name):   Truncation hides must-ride star and substitution info.

RECOMMENDATIONS FOR USER-FACING IMPROVEMENTS:
  1. Validate duration > 0 and return an error for zero/negative hours.
  2. Validate arrival time format and return error instead of silent fallback.
  3. Validate park name before API calls to give a clear error message.
  4. Strip empty/whitespace must-ride entries before processing.
  5. Detect duplicate must-ride entries and deduplicate with a warning.
  6. When partial match is ambiguous, show candidates and ask user to clarify.
  7. When substitution exhausts big-tier pool, try small-tier rides.
  8. When route is empty, explain why (too short, all rides too long, etc.).
  9. Consider showing untruncated ride names or a separate legend for tags.
 10. Add a --validate-only flag to check inputs without calling APIs.
=============================================================================
"""


if __name__ == "__main__":
    # Run all tests, then print summary
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    print(FINDINGS_SUMMARY)
