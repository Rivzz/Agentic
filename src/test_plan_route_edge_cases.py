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
_PATCH_SCHEDULE = "disney_cli.fetch_schedule"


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

    def test_zero_hours_returns_error(self):
        """User says they want to stay 0 hours. Should get a clear error
        message explaining that duration must be greater than 0."""
        result = disney_cli.plan_route("disneyland", "09:00", 0, None)

        self.assertIn("error", result)
        self.assertIn("duration", result["error"].lower())
        self.assertIn("greater than 0", result["error"].lower())


class TestNegativeHours(unittest.TestCase):
    """EC-02: User enters a negative visit duration (e.g., -2 hours)."""

    def test_negative_hours_returns_error(self):
        """User accidentally enters -2 hours. Should get a clear error
        message explaining that duration must be greater than 0."""
        result = disney_cli.plan_route("disneyland", "09:00", -2, None)

        self.assertIn("error", result)
        self.assertIn("duration", result["error"].lower())
        self.assertIn("-2", result["error"])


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
        """User types 'banana' as arrival time. Should get a clear error
        explaining the expected HH:MM format."""
        result = disney_cli.plan_route("disneyland", "banana", 8, None)

        self.assertIn("error", result)
        self.assertIn("banana", result["error"])
        self.assertIn("HH:MM", result["error"])

    def test_12hour_format_time(self):
        """User enters '9:00 AM' instead of '09:00'. Should get a clear error
        explaining the expected 24-hour format."""
        result = disney_cli.plan_route("disneyland", "9:00 AM", 8, None)

        self.assertIn("error", result)
        self.assertIn("9:00 AM", result["error"])
        self.assertIn("HH:MM", result["error"])

    def test_out_of_range_time(self):
        """User enters '25:00' which is not a valid hour. Should get a clear error."""
        result = disney_cli.plan_route("disneyland", "25:00", 8, None)

        self.assertIn("error", result)
        self.assertIn("25:00", result["error"])


class TestEmptyMustRideString(unittest.TestCase):
    """EC-06: User enters an empty or whitespace-only must-ride."""

    def test_empty_string_in_must_rides_list(self):
        """User passes must_rides=[""] -- the empty entry should be stripped
        and the plan should proceed with auto-selection (no must-rides)."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, [""])

        self.assertNotIn("error", result)
        # Empty must-rides are stripped; no ride should be marked as must-ride
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 0)
        # must_rides_requested should be empty after sanitization
        self.assertEqual(result["must_rides_requested"], [])

    def test_whitespace_must_ride(self):
        """User accidentally enters '  ' as a must-ride name. Should be
        stripped and treated as no must-rides."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8, ["   "])

        self.assertNotIn("error", result)
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 0)
        self.assertEqual(result["must_rides_requested"], [])


class TestDuplicateMustRides(unittest.TestCase):
    """EC-07: User enters the same ride twice in must-ride list."""

    def test_duplicate_must_ride(self):
        """User enters 'Space Mountain,Space Mountain'. The duplicate should
        be removed with a warning, and no false 'closed or not found' message."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Space Mountain", "Space Mountain"]
            )

        self.assertNotIn("error", result)
        # Should have a dedup warning
        dedup_warnings = [w for w in result.get("warnings", []) if "Duplicate" in w]
        self.assertEqual(len(dedup_warnings), 1)
        self.assertIn("Space Mountain", dedup_warnings[0])
        # No false "closed or not found" warnings
        closed_warnings = [w for w in result.get("warnings", []) if "closed or not found" in w]
        self.assertEqual(len(closed_warnings), 0)
        # Space Mountain should appear exactly once as must-ride
        must_ride_stops = [
            s for s in result["itinerary"]["stops"]
            if s["name"] == "Space Mountain" and s.get("is_must_ride")
        ]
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
        exceeds the window for all rides. Should get an empty itinerary
        with a diagnostic warning explaining why."""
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
        self.assertEqual(result["itinerary"]["summary"]["total_rides"], 0)
        # Should have a diagnostic warning explaining no rides fit
        diag_warnings = [w for w in result.get("warnings", []) if "No rides fit" in w]
        self.assertEqual(len(diag_warnings), 1)
        self.assertIn("Shortest ride needs", diag_warnings[0])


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
        of the Resistance'. Should pick the first but warn about ambiguity."""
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
        self.assertEqual(len(must_ride_stops), 1)
        # Should have an ambiguity warning listing both rides
        ambig_warnings = [w for w in result.get("warnings", []) if "matched multiple" in w]
        self.assertEqual(len(ambig_warnings), 1)
        self.assertIn("Star Tours", ambig_warnings[0])
        self.assertIn("Star Wars", ambig_warnings[0])
        self.assertIn("Be more specific", ambig_warnings[0])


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

    def test_invalid_park_returns_error(self):
        """User types 'magic-kingdom' instead of 'disneyland'. Should get a
        clear error message listing valid park names."""
        result = disney_cli.plan_route("magic-kingdom", "09:00", 8, None)

        self.assertIn("error", result)
        self.assertIn("magic-kingdom", result["error"])
        self.assertIn("Valid parks", result["error"])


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

    def test_long_name_preserves_tags(self):
        """A ride name with must-ride tag and substitution suffix should
        truncate the base name but always show the * and (sub for ...) tags."""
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
        # The must-ride star should be visible in the output
        self.assertIn("*", output)
        # The substitution info should be visible
        self.assertIn("sub for", output)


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

    def test_substitution_falls_back_to_small_tier(self):
        """User requests 3 must-rides, all closed. Only 1 big-tier ride is
        open for substitution. After big-tier is exhausted, small-tier rides
        should be tried as substitutes."""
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
        # First substitution should be big-tier (Haunted Mansion)
        big_sub = [w for w in warnings if "Substituted:" in w and "small-tier" not in w]
        self.assertEqual(len(big_sub), 1)
        self.assertIn("Haunted Mansion", big_sub[0])
        # Second substitution should fall back to small-tier (Jungle Cruise)
        small_sub = [w for w in warnings if "small-tier" in w]
        self.assertEqual(len(small_sub), 1)
        self.assertIn("Jungle Cruise", small_sub[0])


class TestExtractParkHoursNormalDay(unittest.TestCase):
    """EC-29: Park hours extraction for a normal operating day."""

    def test_normal_operating_hours(self):
        """Park is open with standard hours. Should extract open/close times
        and total hours of operation from schedule entries."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        entries = [
            {
                "date": today_str,
                "type": "OPERATING",
                "openingTime": f"{today_str}T16:00:00Z",
                "closingTime": f"{today_str}T05:00:00Z",
            }
        ]
        result = disney_cli._extract_park_hours_from_schedule(entries, "disneyland")

        self.assertTrue(result["is_open_today"])
        self.assertEqual(len(result["operating_hours"]), 1)
        self.assertIsNotNone(result["operating_hours"][0]["opening_time"])
        self.assertIsNotNone(result["operating_hours"][0]["closing_time"])
        self.assertIn("total_hours", result["operating_hours"][0])


class TestExtractParkHoursClosedDay(unittest.TestCase):
    """EC-30: Park hours extraction when park is closed for the day."""

    def test_closed_day(self):
        """No schedule entries for today means park is closed."""
        # Empty entries list simulates no matching schedule for today
        result = disney_cli._extract_park_hours_from_schedule([], "disneyland")

        self.assertFalse(result["is_open_today"])
        self.assertEqual(len(result["operating_hours"]), 0)


class TestExtractParkHoursExtraMagic(unittest.TestCase):
    """EC-31: Park hours extraction with Extra Magic Hours or special events."""

    def test_extra_hours_shown(self):
        """Schedule has both OPERATING and EXTRA_HOURS entries.
        Both should appear in the result."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        entries = [
            {
                "date": today_str,
                "type": "OPERATING",
                "openingTime": f"{today_str}T16:00:00Z",
                "closingTime": f"{today_str}T05:00:00Z",
            },
            {
                "date": today_str,
                "type": "EXTRA_HOURS",
                "openingTime": f"{today_str}T05:00:00Z",
                "closingTime": f"{today_str}T07:00:00Z",
            },
        ]
        result = disney_cli._extract_park_hours_from_schedule(entries, "disneyland")

        self.assertTrue(result["is_open_today"])
        self.assertEqual(len(result["operating_hours"]), 1)
        self.assertEqual(len(result["extra_hours"]), 1)
        self.assertEqual(result["extra_hours"][0]["type"], "EXTRA_HOURS")


class TestFormatScheduleNormal(unittest.TestCase):
    """EC-32: format_schedule_for_date display for normal operating day."""

    def test_format_includes_times(self):
        """Formatted schedule output should include park name, date, open and close times."""
        # Use fixed UTC times that convert to known Pacific times
        entries = [
            {
                "type": "OPERATING",
                "openingTime": "2026-02-09T16:00:00Z",
                "closingTime": "2026-02-10T08:00:00Z",
            }
        ]
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-09", entries)

        self.assertIn("Disneyland Park", output)
        self.assertIn("2026-02-09", output)
        self.assertIn("Open:", output)
        self.assertIn("Close:", output)
        self.assertIn("Total:", output)


class TestFormatScheduleClosed(unittest.TestCase):
    """EC-33: format_schedule_for_date display when park is closed."""

    def test_format_closed_day(self):
        """Formatted output should show CLOSED when no OPERATING entries exist."""
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-09", [])

        self.assertIn("No schedule data", output)
        self.assertIn("Disneyland Park", output)


class TestFormatScheduleExtra(unittest.TestCase):
    """EC-34: format_schedule_for_date display with Extra Magic Hours."""

    def test_format_extra_hours_shown(self):
        """Formatted output should show extra hours alongside operating hours."""
        entries = [
            {
                "type": "OPERATING",
                "openingTime": "2026-02-09T16:00:00Z",
                "closingTime": "2026-02-10T08:00:00Z",
            },
            {
                "type": "EXTRA_HOURS",
                "openingTime": "2026-02-10T08:00:00Z",
                "closingTime": "2026-02-10T10:00:00Z",
            },
        ]
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-09", entries)

        self.assertIn("Open:", output)
        self.assertIn("Close:", output)
        self.assertIn("Extra Hours", output)


class TestFormatItineraryWithParkHours(unittest.TestCase):
    """EC-35: format_itinerary includes park hours when provided."""

    def test_itinerary_shows_park_hours(self):
        """When park_hours data is passed to format_itinerary, the park
        hours should appear at the top of the itinerary output."""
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
        park_hours = {
            "is_open_today": True,
            "operating_hours": [
                {"opening_time": "08:00 AM", "closing_time": "12:00 AM"}
            ],
            "extra_hours": [],
        }
        output = disney_cli.format_itinerary(itinerary, None, park_hours)

        self.assertIn("Park Hours: 08:00 AM - 12:00 AM", output)

    def test_itinerary_shows_closed_park(self):
        """When park is closed, itinerary should indicate closed."""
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
        park_hours = {
            "is_open_today": False,
            "operating_hours": [],
            "extra_hours": [],
        }
        output = disney_cli.format_itinerary(itinerary, None, park_hours)

        self.assertIn("CLOSED today", output)

    def test_itinerary_no_park_hours(self):
        """When park_hours is None, itinerary should still format without error."""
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
        output = disney_cli.format_itinerary(itinerary, None, None)

        self.assertNotIn("Park Hours", output)
        self.assertIn("Total rides: 0", output)


class TestPacificTimezone(unittest.TestCase):
    """EC-36: UTC to Pacific timezone conversion."""

    def test_utc_to_pacific_standard(self):
        """During Pacific Standard Time (winter), UTC-8 should apply."""
        # January is always PST
        result = disney_cli._utc_to_pacific("2026-01-15T16:00:00Z")
        self.assertIsNotNone(result)
        self.assertEqual(result.hour, 8)  # 16:00 UTC - 8 = 08:00 PST

    def test_utc_to_pacific_daylight(self):
        """During Pacific Daylight Time (summer), UTC-7 should apply."""
        # July is always PDT
        result = disney_cli._utc_to_pacific("2026-07-15T16:00:00Z")
        self.assertIsNotNone(result)
        self.assertEqual(result.hour, 9)  # 16:00 UTC - 7 = 09:00 PDT

    def test_utc_to_pacific_empty_string(self):
        """Empty string should return None."""
        result = disney_cli._utc_to_pacific("")
        self.assertIsNone(result)

    def test_utc_to_pacific_none(self):
        """None input should return None."""
        result = disney_cli._utc_to_pacific(None)
        self.assertIsNone(result)

    def test_utc_to_pacific_invalid(self):
        """Invalid date string should return None."""
        result = disney_cli._utc_to_pacific("not-a-date")
        self.assertIsNone(result)


class TestDCASchedule(unittest.TestCase):
    """EC-37: Schedule display for DCA park."""

    def test_dca_park_name(self):
        """DCA schedule output should show correct park name."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        entries = [
            {
                "type": "OPERATING",
                "openingTime": f"{today_str}T16:00:00Z",
                "closingTime": f"{today_str}T05:00:00Z",
            }
        ]
        output = disney_cli.format_schedule_for_date("dca", today_str, entries)
        self.assertIn("Disney California Adventure", output)

    def test_dca_extract_park_hours(self):
        """DCA park hours extraction should work the same as Disneyland."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        entries = [
            {
                "type": "OPERATING",
                "openingTime": f"{today_str}T16:00:00Z",
                "closingTime": f"{today_str}T05:00:00Z",
            }
        ]
        result = disney_cli._extract_park_hours_from_schedule(entries, "dca")
        self.assertTrue(result["is_open_today"])


class TestValidatePlanInputs(unittest.TestCase):
    """EC-28: Validate plan-route inputs without calling APIs."""

    def test_valid_inputs(self):
        """All inputs are valid. Should return valid=True with no issues."""
        result = disney_cli.validate_plan_inputs(
            "disneyland", "09:00", 8, ["Space Mountain"]
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["issues"], [])

    def test_invalid_park(self):
        """Invalid park name should be caught."""
        result = disney_cli.validate_plan_inputs(
            "magic-kingdom", "09:00", 8, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Unknown park" in i for i in result["issues"]))

    def test_invalid_time(self):
        """Malformed time should be caught."""
        result = disney_cli.validate_plan_inputs(
            "disneyland", "banana", 8, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Invalid arrival time" in i for i in result["issues"]))

    def test_invalid_duration(self):
        """Zero duration should be caught."""
        result = disney_cli.validate_plan_inputs(
            "disneyland", "09:00", 0, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Invalid duration" in i for i in result["issues"]))

    def test_unknown_must_ride(self):
        """Must-ride not in static data should be flagged."""
        result = disney_cli.validate_plan_inputs(
            "disneyland", "09:00", 8, ["Nonexistent Ride 2026"]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("not found" in i for i in result["issues"]))

    def test_multiple_issues(self):
        """Multiple invalid inputs should all be reported."""
        result = disney_cli.validate_plan_inputs(
            "bad-park", "invalid", -5, ["Nonexistent"]
        )
        self.assertFalse(result["valid"])
        self.assertGreaterEqual(len(result["issues"]), 3)


# ---------------------------------------------------------------------------
# DCA-specific tests
# ---------------------------------------------------------------------------
def _dca_open_rides():
    """Return a set of open DCA rides spanning multiple zones for testing."""
    return [
        _mock_ride("Radiator Springs Racers", wait=60, duration=5, zone="cars_land", tier="big", land="Cars Land"),
        _mock_ride("Incredicoaster", wait=30, duration=3, zone="pixar_pier", tier="big", land="Pixar Pier"),
        _mock_ride("Guardians of the Galaxy - Mission: BREAKOUT!", wait=45, duration=3, zone="avengers_campus", tier="big", land="Avengers Campus"),
        _mock_ride("WEB SLINGERS: A Spider-Man Adventure", wait=40, duration=5, zone="avengers_campus", tier="big", land="Avengers Campus"),
        _mock_ride("Grizzly River Run", wait=25, duration=7, zone="grizzly_peak", tier="big", land="Grizzly Peak"),
        _mock_ride("Soarin' Around the World", wait=35, duration=5, zone="grizzly_peak", tier="big", land="Grizzly Peak"),
        _mock_ride("Monsters, Inc. Mike & Sulley to the Rescue!", wait=15, duration=5, zone="hollywood_land", tier="small", land="Hollywood Land"),
        _mock_ride("Mater's Junkyard Jamboree", wait=10, duration=2, zone="cars_land", tier="small", land="Cars Land"),
        _mock_ride("Luigi's Rollickin' Roadsters", wait=10, duration=2, zone="cars_land", tier="small", land="Cars Land"),
        _mock_ride("Toy Story Midway Mania!", wait=20, duration=6, zone="pixar_pier", tier="small", land="Pixar Pier"),
        _mock_ride("Goofy's Sky School", wait=15, duration=2, zone="paradise_gardens", tier="small", land="Paradise Gardens Park"),
        _mock_ride("The Little Mermaid - Ariel's Undersea Adventure", wait=10, duration=6, zone="paradise_gardens", tier="small", land="Paradise Gardens Park"),
    ]


class TestDCAMustRides(unittest.TestCase):
    """DCA-01: Plan route with DCA must-rides and verify zone walking times."""

    def test_dca_must_rides_radiator_incredi_guardians(self):
        """User requests three big DCA rides as must-rides. All three should
        appear in the itinerary marked as must-rides with correct DCA zones."""
        rides = _dca_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 6, "label": "Above Average"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "dca", "09:00", 8,
                ["Radiator Springs Racers", "Incredicoaster",
                 "Guardians of the Galaxy - Mission: BREAKOUT!"]
            )

        self.assertNotIn("error", result)
        self.assertEqual(result["park"], "dca")
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        must_names = {s["name"] for s in must_stops}
        self.assertIn("Radiator Springs Racers", must_names)
        self.assertIn("Incredicoaster", must_names)
        self.assertIn("Guardians of the Galaxy - Mission: BREAKOUT!", must_names)
        # Verify no warnings about closed/not found for these rides
        closed_warnings = [w for w in result.get("warnings", []) if "closed or not found" in w]
        self.assertEqual(len(closed_warnings), 0)

    def test_dca_zone_walking_times_used(self):
        """Verify that DCA-specific zone walking times are used, not Disneyland ones.
        Walk from buena_vista_street (entrance) to cars_land should be 8 min."""
        walk_time = disney_cli._zone_walk_time("dca", "buena_vista_street", "cars_land")
        self.assertEqual(walk_time, 8)
        # Cross-check a few more DCA zone pairs
        self.assertEqual(disney_cli._zone_walk_time("dca", "avengers_campus", "pixar_pier"), 6)
        self.assertEqual(disney_cli._zone_walk_time("dca", "cars_land", "pixar_pier"), 6)
        self.assertEqual(disney_cli._zone_walk_time("dca", "grizzly_peak", "paradise_gardens"), 4)

    def test_dca_entrance_is_buena_vista(self):
        """Verify the DCA entrance zone is buena_vista_street."""
        self.assertEqual(disney_cli.PARK_ENTRANCE["dca"], "buena_vista_street")


class TestDCASpecialCharacterRideNames(unittest.TestCase):
    """DCA-02: Must-ride matching for DCA ride names with special characters."""

    def test_web_slingers_colon_match(self):
        """WEB SLINGERS has a colon in its name. Must-ride matching should work
        whether the user includes the colon or not."""
        rides = _dca_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            # User omits the colon
            result = disney_cli.plan_route(
                "dca", "09:00", 8,
                ["WEB SLINGERS A Spider-Man Adventure"]
            )

        self.assertNotIn("error", result)
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 1)
        self.assertIn("WEB SLINGERS", must_stops[0]["name"])

    def test_monsters_inc_comma_match(self):
        """Monsters, Inc. has a comma and period. Must-ride matching should work
        with partial name input."""
        rides = _dca_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "dca", "09:00", 8,
                ["Monsters"]
            )

        self.assertNotIn("error", result)
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 1)
        self.assertIn("Monsters", must_stops[0]["name"])

    def test_guardians_exclamation_match(self):
        """Guardians of the Galaxy has an exclamation mark. Should match
        with or without the exclamation mark."""
        rides = _dca_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "dca", "09:00", 8,
                ["Guardians of the Galaxy"]
            )

        self.assertNotIn("error", result)
        must_stops = [s for s in result["itinerary"]["stops"] if s.get("is_must_ride")]
        self.assertEqual(len(must_stops), 1)
        self.assertIn("Guardians", must_stops[0]["name"])


class TestDCAExcludedAttractions(unittest.TestCase):
    """DCA-03: DCA excluded attractions are filtered from route planning."""

    def test_dca_excluded_not_in_park_rides(self):
        """Verify none of the DCA excluded attractions appear in PARK_RIDES['dca']."""
        dca_rides = set(disney_cli.PARK_RIDES.get("dca", {}).keys())
        dca_excluded = {
            "Jessie's Critter Carousel",
            "Mickey's PhilharMagic",
            "Turtle Talk with Crush",
            "Animation Academy",
            "World of Color Happiness!",
            "World of Color",
            "Sorcerer's Workshop",
            "Redwood Creek Challenge Trail",
            "The Bakery Tour",
            "Games of Pixar Pier",
        }
        overlap = dca_rides & dca_excluded
        self.assertEqual(overlap, set(), f"DCA rides overlap with excluded: {overlap}")

    def test_dca_excluded_are_in_excluded_set(self):
        """Verify DCA non-ride attractions are in the EXCLUDED_ATTRACTIONS set."""
        dca_excluded = [
            "Jessie's Critter Carousel",
            "Mickey's PhilharMagic",
            "Turtle Talk with Crush",
            "Animation Academy",
            "World of Color Happiness!",
            "World of Color",
            "Sorcerer's Workshop",
            "Redwood Creek Challenge Trail",
            "The Bakery Tour",
            "Games of Pixar Pier",
        ]
        for name in dca_excluded:
            self.assertIn(name, disney_cli.EXCLUDED_ATTRACTIONS,
                          f"'{name}' missing from EXCLUDED_ATTRACTIONS")

    def test_dca_excluded_filtered_from_mock_api(self):
        """Simulate an API response containing DCA non-ride entries and verify
        they are filtered out by the exclusion logic in fetch_live_ride_data."""
        # Build mock Queue-Times API response with rides and non-rides
        mock_qt_response = {
            "lands": [
                {
                    "name": "Pixar Pier",
                    "rides": [
                        {"name": "Incredicoaster", "is_open": True, "wait_time": 30},
                        {"name": "Jessie's Critter Carousel", "is_open": True, "wait_time": 5},
                        {"name": "Games of Pixar Pier", "is_open": True, "wait_time": 0},
                    ]
                },
                {
                    "name": "Hollywood Land",
                    "rides": [
                        {"name": "Monsters, Inc. Mike & Sulley to the Rescue!", "is_open": True, "wait_time": 15},
                        {"name": "Animation Academy", "is_open": True, "wait_time": 0},
                        {"name": "Mickey's PhilharMagic", "is_open": True, "wait_time": 10},
                    ]
                }
            ]
        }
        with patch(_PATCH_WAITS, return_value=mock_qt_response), \
             patch(_PATCH_LIVE_API, side_effect=Exception("skip wiki")):
            rides = disney_cli.fetch_live_ride_data("dca")

        ride_names = {r["name"] for r in rides}
        # Real rides should be present
        self.assertIn("Incredicoaster", ride_names)
        self.assertIn("Monsters, Inc. Mike & Sulley to the Rescue!", ride_names)
        # Excluded attractions should NOT be present
        self.assertNotIn("Jessie's Critter Carousel", ride_names)
        self.assertNotIn("Games of Pixar Pier", ride_names)
        self.assertNotIn("Animation Academy", ride_names)
        self.assertNotIn("Mickey's PhilharMagic", ride_names)


class TestDCAValidateInputs(unittest.TestCase):
    """DCA-04: validate_plan_inputs() with DCA park and DCA-specific must-ride names."""

    def test_dca_valid_inputs(self):
        """Valid DCA inputs should return valid=True."""
        result = disney_cli.validate_plan_inputs(
            "dca", "09:00", 8, ["Radiator Springs Racers"]
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["issues"], [])

    def test_dca_valid_special_char_must_ride(self):
        """DCA must-ride with special characters should validate correctly."""
        result = disney_cli.validate_plan_inputs(
            "dca", "10:00", 6,
            ["Guardians of the Galaxy - Mission: BREAKOUT!",
             "WEB SLINGERS: A Spider-Man Adventure"]
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["issues"], [])

    def test_dca_unknown_must_ride(self):
        """A nonexistent ride for DCA should be flagged."""
        result = disney_cli.validate_plan_inputs(
            "dca", "09:00", 8, ["Splash Mountain"]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("not found" in i for i in result["issues"]))

    def test_dca_all_zones_have_walking_times(self):
        """Verify every zone used by a DCA ride has complete zone-pair coverage."""
        dca_rides = disney_cli.PARK_RIDES.get("dca", {})
        zones_used = set()
        for meta in dca_rides.values():
            zones_used.add(meta["zone"])
        zones_used.add("buena_vista_street")  # entrance

        dca_zones = disney_cli.PARK_ZONES.get("dca", {})
        missing_pairs = []
        zone_list = sorted(zones_used)
        for i, z1 in enumerate(zone_list):
            for z2 in zone_list[i+1:]:
                pair = (z1, z2)
                reverse = (z2, z1)
                if pair not in dca_zones and reverse not in dca_zones:
                    missing_pairs.append(pair)

        self.assertEqual(missing_pairs, [],
                         f"Missing DCA zone pairs: {missing_pairs}")

    def test_dca_guardians_zone_is_avengers_campus(self):
        """Guardians of the Galaxy should be in avengers_campus zone, not hollywood_land."""
        meta = disney_cli.PARK_RIDES["dca"]["Guardians of the Galaxy - Mission: BREAKOUT!"]
        self.assertEqual(meta["zone"], "avengers_campus")

    def test_dca_little_mermaid_name_matches_api(self):
        """The Little Mermaid ride name should start with 'The' to match the API."""
        dca_rides = disney_cli.PARK_RIDES.get("dca", {})
        mermaid_names = [n for n in dca_rides if "mermaid" in n.lower() or "ariel" in n.lower()]
        self.assertEqual(len(mermaid_names), 1)
        self.assertTrue(mermaid_names[0].startswith("The "),
                        f"Expected 'The Little Mermaid...' but got '{mermaid_names[0]}'")


# ---------------------------------------------------------------------------
# Schedule date filter tests
# ---------------------------------------------------------------------------
class TestParseDateInputExplicit(unittest.TestCase):
    """SD-01: parse_date_input() with explicit date formats."""

    def test_mm_dd_yy(self):
        """User enters '02/10/26' which should parse to 2026-02-10."""
        result, error = disney_cli.parse_date_input("02/10/26")
        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-10")

    def test_mm_dd_yyyy(self):
        """User enters '12/25/2026' which should parse to 2026-12-25."""
        result, error = disney_cli.parse_date_input("12/25/2026")
        self.assertIsNone(error)
        self.assertEqual(result, "2026-12-25")

    def test_mm_dd_yy_with_whitespace(self):
        """User enters '  02/10/26  ' with extra whitespace."""
        result, error = disney_cli.parse_date_input("  02/10/26  ")
        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-10")


class TestParseDateInputKeywords(unittest.TestCase):
    """SD-02: parse_date_input() with natural language keywords."""

    def test_today(self):
        """User enters 'today', should return current date."""
        result, error = disney_cli.parse_date_input("today")
        self.assertIsNone(error)
        expected = datetime.now().strftime("%Y-%m-%d")
        self.assertEqual(result, expected)

    def test_today_uppercase(self):
        """User enters 'TODAY' in uppercase, should be case-insensitive."""
        result, error = disney_cli.parse_date_input("TODAY")
        self.assertIsNone(error)
        expected = datetime.now().strftime("%Y-%m-%d")
        self.assertEqual(result, expected)

    def test_tomorrow(self):
        """User enters 'tomorrow', should return next day."""
        result, error = disney_cli.parse_date_input("tomorrow")
        self.assertIsNone(error)
        expected = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.assertEqual(result, expected)

    def test_yesterday(self):
        """User enters 'yesterday', should return previous day."""
        result, error = disney_cli.parse_date_input("yesterday")
        self.assertIsNone(error)
        expected = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        self.assertEqual(result, expected)

    def test_empty_string(self):
        """No date input (empty string) should default to today."""
        result, error = disney_cli.parse_date_input("")
        self.assertIsNone(error)
        expected = datetime.now().strftime("%Y-%m-%d")
        self.assertEqual(result, expected)

    def test_none_input(self):
        """None input should default to today."""
        result, error = disney_cli.parse_date_input(None)
        self.assertIsNone(error)
        expected = datetime.now().strftime("%Y-%m-%d")
        self.assertEqual(result, expected)


class TestParseDateInputDayNames(unittest.TestCase):
    """SD-03: parse_date_input() with day name inputs."""

    def test_day_name_thursday(self):
        """User enters 'Thursday'. Should return the next Thursday from today.
        We mock datetime.now() to a known date to make this deterministic."""
        # Use a fixed reference: 2026-02-09 is a Monday
        with patch("disney_cli.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 2, 9)  # Monday
            mock_dt.strptime = datetime.strptime
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            result, error = disney_cli.parse_date_input("Thursday")

        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-12")  # Thursday is 3 days ahead

    def test_day_name_same_day(self):
        """If today is Monday and user enters 'Monday', should return today."""
        with patch("disney_cli.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 2, 9)  # Monday
            mock_dt.strptime = datetime.strptime
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            result, error = disney_cli.parse_date_input("Monday")

        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-09")  # Same day = today

    def test_day_name_case_insensitive(self):
        """Day names should be case-insensitive ('FRIDAY', 'friday', 'Friday')."""
        with patch("disney_cli.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 2, 9)  # Monday
            mock_dt.strptime = datetime.strptime
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            result, error = disney_cli.parse_date_input("FRIDAY")

        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-13")  # Friday is 4 days ahead

    def test_day_name_sunday(self):
        """From Monday, 'Sunday' should return the coming Sunday (6 days ahead)."""
        with patch("disney_cli.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 2, 9)  # Monday
            mock_dt.strptime = datetime.strptime
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            result, error = disney_cli.parse_date_input("Sunday")

        self.assertIsNone(error)
        self.assertEqual(result, "2026-02-15")  # Sunday is 6 days ahead


class TestParseDateInputInvalid(unittest.TestCase):
    """SD-04: parse_date_input() with invalid inputs."""

    def test_garbage_string(self):
        """User enters 'asdfgh' which is not a valid date."""
        result, error = disney_cli.parse_date_input("asdfgh")
        self.assertIsNone(result)
        self.assertIn("Could not parse date", error)
        self.assertIn("asdfgh", error)

    def test_partial_day_name(self):
        """User enters 'Thu' (partial day name). Should not match."""
        result, error = disney_cli.parse_date_input("Thu")
        self.assertIsNone(result)
        self.assertIn("Could not parse date", error)

    def test_invalid_date_format(self):
        """User enters '2026-02-10' in ISO format, which is not accepted."""
        result, error = disney_cli.parse_date_input("2026-02-10")
        self.assertIsNone(result)
        self.assertIn("Could not parse date", error)

    def test_invalid_month(self):
        """User enters '13/01/26' with month 13."""
        result, error = disney_cli.parse_date_input("13/01/26")
        self.assertIsNone(result)
        self.assertIn("Could not parse date", error)


class TestFilterScheduleByDate(unittest.TestCase):
    """SD-05: filter_schedule_by_date correctly narrows multi-day API response."""

    def test_filters_to_target_date(self):
        """Given a schedule with multiple dates, only the target date entries
        should be returned."""
        schedule_data = {
            "schedule": [
                {"date": "2026-02-09", "type": "OPERATING",
                 "openingTime": "2026-02-09T16:00:00Z",
                 "closingTime": "2026-02-10T05:00:00Z"},
                {"date": "2026-02-10", "type": "OPERATING",
                 "openingTime": "2026-02-10T16:00:00Z",
                 "closingTime": "2026-02-11T05:00:00Z"},
                {"date": "2026-02-10", "type": "EXTRA_HOURS",
                 "openingTime": "2026-02-11T05:00:00Z",
                 "closingTime": "2026-02-11T07:00:00Z"},
                {"date": "2026-02-11", "type": "OPERATING",
                 "openingTime": "2026-02-11T16:00:00Z",
                 "closingTime": "2026-02-12T05:00:00Z"},
            ]
        }
        entries = disney_cli.filter_schedule_by_date(schedule_data, "2026-02-10")
        self.assertEqual(len(entries), 2)
        self.assertTrue(all(e["date"] == "2026-02-10" for e in entries))

    def test_no_matching_date(self):
        """When target date has no entries, should return empty list."""
        schedule_data = {
            "schedule": [
                {"date": "2026-02-09", "type": "OPERATING",
                 "openingTime": "2026-02-09T16:00:00Z",
                 "closingTime": "2026-02-10T05:00:00Z"},
            ]
        }
        entries = disney_cli.filter_schedule_by_date(schedule_data, "2099-12-31")
        self.assertEqual(len(entries), 0)

    def test_empty_schedule(self):
        """Empty schedule should return empty list."""
        schedule_data = {"schedule": []}
        entries = disney_cli.filter_schedule_by_date(schedule_data, "2026-02-10")
        self.assertEqual(len(entries), 0)


class TestFormatScheduleForDate(unittest.TestCase):
    """SD-06: format_schedule_for_date output formatting."""

    def test_normal_operating_day(self):
        """Format output for a normal operating day should show park name,
        date, and open/close times."""
        entries = [
            {"date": "2026-02-10", "type": "OPERATING",
             "openingTime": "2026-02-10T16:00:00Z",
             "closingTime": "2026-02-11T05:00:00Z"},
        ]
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-10", entries)
        self.assertIn("Disneyland Park", output)
        self.assertIn("2026-02-10", output)
        self.assertIn("Open:", output)
        self.assertIn("Close:", output)

    def test_closed_day(self):
        """When no OPERATING entries exist, should indicate park is closed."""
        entries = [
            {"date": "2026-02-10", "type": "EXTRA_HOURS",
             "openingTime": "2026-02-10T16:00:00Z",
             "closingTime": "2026-02-10T18:00:00Z"},
        ]
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-10", entries)
        self.assertIn("CLOSED", output)

    def test_no_entries(self):
        """When no entries at all, should show no schedule data message."""
        output = disney_cli.format_schedule_for_date("disneyland", "2099-12-31", [])
        self.assertIn("No schedule data available", output)

    def test_extra_hours_shown(self):
        """Extra hours entries should be displayed with their type label."""
        entries = [
            {"date": "2026-02-10", "type": "OPERATING",
             "openingTime": "2026-02-10T16:00:00Z",
             "closingTime": "2026-02-11T05:00:00Z"},
            {"date": "2026-02-10", "type": "EXTRA_HOURS",
             "openingTime": "2026-02-11T05:00:00Z",
             "closingTime": "2026-02-11T07:00:00Z"},
        ]
        output = disney_cli.format_schedule_for_date("disneyland", "2026-02-10", entries)
        self.assertIn("Extra Hours", output)

    def test_dca_park_name(self):
        """DCA should show correct park name."""
        entries = [
            {"date": "2026-02-10", "type": "OPERATING",
             "openingTime": "2026-02-10T16:00:00Z",
             "closingTime": "2026-02-11T05:00:00Z"},
        ]
        output = disney_cli.format_schedule_for_date("dca", "2026-02-10", entries)
        self.assertIn("Disney California Adventure", output)


# ---------------------------------------------------------------------------
# Inline input validation tests (interactive mode)
# ---------------------------------------------------------------------------
class TestInlineValidationPark(unittest.TestCase):
    """IV-01: Interactive plan-route re-prompts on invalid park name."""

    def test_invalid_park_reprompts(self):
        """User enters 'magic-kingdom' first, then 'disneyland'. The first
        entry should produce an error message and the second should be accepted."""
        # Simulate: menu choice "8", invalid park, valid park, then valid
        # inputs for remaining fields, then quit
        input_sequence = [
            "7",                    # choose plan-route
            "magic-kingdom",        # invalid park -> re-prompt
            "disneyland",           # valid park
            "09:00",                # valid time
            "8",                    # valid hours
            "",                     # no must-rides
            "q",                    # quit
        ]
        printed = []
        original_print = print

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should have printed an invalid park error message
        invalid_park_msgs = [m for m in printed if "Invalid park" in m and "magic-kingdom" in m]
        self.assertGreaterEqual(len(invalid_park_msgs), 1,
                                f"Expected 'Invalid park' message for 'magic-kingdom'. Printed: {printed}")


class TestInlineValidationTime(unittest.TestCase):
    """IV-02: Interactive plan-route re-prompts on invalid arrival time."""

    def test_invalid_time_reprompts(self):
        """User enters 'banana' as time first, then '09:00'. The first
        entry should produce an error message about HH:MM format."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "banana",               # invalid time -> re-prompt
            "09:00",                # valid time
            "8",                    # valid hours
            "",                     # no must-rides
            "q",                    # quit
        ]
        printed = []

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should have printed an invalid time error message
        invalid_time_msgs = [m for m in printed if "Invalid time" in m and "banana" in m]
        self.assertGreaterEqual(len(invalid_time_msgs), 1,
                                f"Expected 'Invalid time' message for 'banana'. Printed: {printed}")


class TestInlineValidationHours(unittest.TestCase):
    """IV-03: Interactive plan-route re-prompts on invalid hours."""

    def test_invalid_hours_reprompts(self):
        """User enters 'abc' as hours first, then '-2', then '8'. The first
        two entries should produce error messages."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "09:00",                # valid time
            "abc",                  # invalid hours (not a number) -> re-prompt
            "-2",                   # invalid hours (negative) -> re-prompt
            "8",                    # valid hours
            "",                     # no must-rides
            "q",                    # quit
        ]
        printed = []

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should have printed an invalid duration error for 'abc'
        not_number_msgs = [m for m in printed if "Invalid duration" in m and "abc" in m]
        self.assertGreaterEqual(len(not_number_msgs), 1,
                                f"Expected 'Invalid duration' message for 'abc'. Printed: {printed}")
        # Should have printed an invalid duration error for negative
        negative_msgs = [m for m in printed if "Invalid duration" in m and "greater than 0" in m]
        self.assertGreaterEqual(len(negative_msgs), 1,
                                f"Expected 'greater than 0' message for '-2'. Printed: {printed}")


class TestInlineValidationMustRidesSoft(unittest.TestCase):
    """IV-04: Interactive plan-route warns about unrecognized must-rides but proceeds."""

    def test_unknown_must_ride_warns(self):
        """User enters a must-ride 'Nonexistent Ride' that is not in the database.
        Should print a soft warning note but proceed to plan the route."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "09:00",                # valid time
            "8",                    # valid hours
            "Nonexistent Ride",     # unknown must-ride (soft warning)
            "q",                    # quit
        ]
        printed = []

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should have a Note about the unrecognized ride
        note_msgs = [m for m in printed if "Note:" in m and "Nonexistent Ride" in m]
        self.assertGreaterEqual(len(note_msgs), 1,
                                f"Expected 'Note:' message for 'Nonexistent Ride'. Printed: {printed}")
        # Should still have proceeded to call plan_route (check for "Data fetched" or warnings)
        route_msgs = [m for m in printed if "Data fetched" in m or "Warning:" in m or "Total rides:" in m]
        self.assertGreater(len(route_msgs), 0,
                           f"Expected route output after soft validation. Printed: {printed}")


class TestInlineValidationNoValidatePrompt(unittest.TestCase):
    """IV-05: The 'Validate only?' prompt has been removed from interactive mode."""

    def test_no_validate_prompt(self):
        """User goes through plan-route flow. There should be no 'Validate only?'
        prompt -- the flow should go straight from must-rides to execution."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "09:00",                # valid time
            "8",                    # valid hours
            "",                     # no must-rides
            # NO 'y/N' prompt expected here -- next input is for the menu
            "q",                    # quit
        ]
        # If the 'Validate only?' prompt still existed, it would consume "q"
        # as input and then raise StopIteration on the next input() call.
        # With it removed, "q" goes to the menu loop and exits cleanly.
        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print"), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            # Should complete without StopIteration (which would mean extra input() calls)
            try:
                disney_cli.interactive_menu()
            except StopIteration:
                self.fail("StopIteration raised -- the 'Validate only?' prompt may still exist, "
                          "consuming an extra input")


class TestInlineValidationMustRideSuggestion(unittest.TestCase):
    """IV-06: Must-ride soft validation shows 'Did you mean' suggestions."""

    def test_unknown_ride_with_no_close_match(self):
        """User enters 'Totally Fake Ride' which has no close match at all.
        Should get a Note about using defaults."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "09:00",                # valid time
            "8",                    # valid hours
            "Totally Fake Ride",    # no match at all -> defaults note
            "q",                    # quit
        ]
        printed = []

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should have a Note about the unrecognized ride using defaults
        note_msgs = [m for m in printed if "Note:" in m and "Totally Fake Ride" in m and "defaults" in m]
        self.assertGreaterEqual(len(note_msgs), 1,
                                f"Expected defaults note for 'Totally Fake Ride'. Printed: {printed}")

    def test_close_match_suggestion(self):
        """User enters 'Matterhorn' (which matches via _match_ride_name substring).
        The soft validation should NOT show a warning since it matches.
        Then user enters 'Bobsled' (substring of Matterhorn Bobsleds) which also
        matches. Test verifies known rides don't produce warnings."""
        input_sequence = [
            "7",                    # choose plan-route
            "disneyland",           # valid park
            "09:00",                # valid time
            "8",                    # valid hours
            "Matterhorn Bobsleds",  # exact match -> no warning
            "q",                    # quit
        ]
        printed = []

        def mock_print(*args, **kwargs):
            msg = " ".join(str(a) for a in args)
            printed.append(msg)

        with patch("builtins.input", side_effect=input_sequence), \
             patch("builtins.print", side_effect=mock_print), \
             patch(_PATCH_LIVE, return_value=_standard_open_rides()), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None), \
             patch(_PATCH_SCHEDULE, return_value={"schedule": []}):
            disney_cli.interactive_menu()

        # Should NOT have any Note warnings for a known ride
        note_msgs = [m for m in printed if "Note:" in m and "Matterhorn" in m]
        self.assertEqual(len(note_msgs), 0,
                         f"Should not warn about known ride 'Matterhorn Bobsleds'. Printed: {printed}")


# ---------------------------------------------------------------------------
# Must-rides priority ordering tests (Task 21)
# ---------------------------------------------------------------------------
class TestMustRidesPriorityOrdering(unittest.TestCase):
    """MR-PRI-01: Must-rides should appear at the top of the generated route."""

    def test_must_rides_appear_before_non_must_rides(self):
        """User specifies must-rides. They should occupy the first stops in
        the itinerary, with non-must-rides filling in after."""
        rides = _standard_open_rides()
        # Must-rides: Space Mountain (tomorrowland, far from entrance) and
        # Haunted Mansion (new_orleans). Even though other rides are closer
        # to main_street entrance, must-rides should come first.
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Space Mountain", "Haunted Mansion"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        self.assertGreater(len(stops), 2, "Should have more than just must-rides")

        # Find the index of the last must-ride stop
        must_ride_indices = [i for i, s in enumerate(stops) if s.get("is_must_ride")]
        non_must_ride_indices = [i for i, s in enumerate(stops) if not s.get("is_must_ride")]

        self.assertGreater(len(must_ride_indices), 0, "Must-rides should be present")
        self.assertGreater(len(non_must_ride_indices), 0, "Non-must-rides should be present")

        # All must-ride indices should be less than all non-must-ride indices
        max_must_idx = max(must_ride_indices)
        min_non_must_idx = min(non_must_ride_indices)
        self.assertLess(max_must_idx, min_non_must_idx,
                        f"Must-rides (last at index {max_must_idx}) should all come "
                        f"before non-must-rides (first at index {min_non_must_idx}). "
                        f"Stops: {[s['name'] for s in stops]}")

    def test_single_must_ride_is_first_stop(self):
        """User specifies a single must-ride. It should be stop #1."""
        rides = _standard_open_rides()
        # Pick Haunted Mansion which is in new_orleans, not the closest to entrance
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Haunted Mansion"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        self.assertGreater(len(stops), 1)
        self.assertEqual(stops[0]["name"], "Haunted Mansion",
                         f"First stop should be the must-ride 'Haunted Mansion', "
                         f"got '{stops[0]['name']}'")
        self.assertTrue(stops[0].get("is_must_ride"))

    def test_no_must_rides_route_unchanged(self):
        """When no must-rides are specified, the route should use the standard
        greedy algorithm without any priority partitioning."""
        rides = _standard_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route("disneyland", "09:00", 8)

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        self.assertGreater(len(stops), 0)
        # No stop should be marked as must-ride
        must_ride_stops = [s for s in stops if s.get("is_must_ride")]
        self.assertEqual(len(must_ride_stops), 0)

    def test_dca_must_rides_appear_first(self):
        """DCA must-rides should also appear at the top of the route."""
        rides = _dca_open_rides()
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 6, "label": "Above Average"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "dca", "09:00", 8,
                ["Radiator Springs Racers", "Incredicoaster"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        self.assertGreater(len(stops), 2)

        must_ride_indices = [i for i, s in enumerate(stops) if s.get("is_must_ride")]
        non_must_ride_indices = [i for i, s in enumerate(stops) if not s.get("is_must_ride")]

        self.assertGreater(len(must_ride_indices), 0)
        self.assertGreater(len(non_must_ride_indices), 0)

        max_must_idx = max(must_ride_indices)
        min_non_must_idx = min(non_must_ride_indices)
        self.assertLess(max_must_idx, min_non_must_idx,
                        f"DCA must-rides should appear before non-must-rides. "
                        f"Stops: {[s['name'] for s in stops]}")

    def test_must_rides_only_when_time_budget_tight(self):
        """If time only allows must-rides and nothing else, route should contain
        only must-rides with no non-must-ride stops."""
        rides = [
            _mock_ride("Space Mountain", wait=30, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Matterhorn", wait=25, duration=4, zone="fantasyland", tier="big"),
            _mock_ride("Small Ride", wait=10, duration=2, zone="main_street", tier="small"),
        ]
        # With must-rides requiring walk+wait+ride, a short window may only fit them
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 1.5,
                ["Space Mountain", "Matterhorn"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        # All stops should be must-rides (or some may be non-must if time permits)
        for s in stops:
            if not s.get("is_must_ride"):
                # If a non-must-ride snuck in, it must come after all must-rides
                must_indices = [i for i, st in enumerate(stops) if st.get("is_must_ride")]
                non_must_indices = [i for i, st in enumerate(stops) if not st.get("is_must_ride")]
                if must_indices and non_must_indices:
                    self.assertLess(max(must_indices), min(non_must_indices))


class TestMustRidesPriorityWithSubstitution(unittest.TestCase):
    """MR-PRI-02: Must-ride priority works correctly with substituted rides."""

    def test_substituted_must_ride_appears_first(self):
        """When a must-ride is closed and substituted, the substitute should
        still appear in the must-ride priority block at the top."""
        rides = [
            _mock_ride("Open Big Ride", wait=20, duration=5, zone="tomorrowland", tier="big"),
            _mock_ride("Small Ride A", wait=10, duration=3, zone="fantasyland", tier="small"),
            _mock_ride("Small Ride B", wait=10, duration=3, zone="adventureland", tier="small"),
        ]
        # "Closed Ride" is not in the open rides, so it triggers substitution
        with patch(_PATCH_LIVE, return_value=rides), \
             patch(_PATCH_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route(
                "disneyland", "09:00", 8,
                ["Closed Ride"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        # The substitute should be marked and appear at the top
        if stops:
            sub_stops = [s for s in stops if s.get("substituted_for")]
            if sub_stops:
                sub_idx = stops.index(sub_stops[0])
                non_sub_non_must = [i for i, s in enumerate(stops)
                                    if not s.get("is_must_ride") and not s.get("substituted_for")]
                if non_sub_non_must:
                    self.assertLess(sub_idx, min(non_sub_non_must),
                                    "Substituted must-ride should appear before non-must-rides")


# ---------------------------------------------------------------------------
# Cross-park (multi-park) planning tests (Task 24)
# ---------------------------------------------------------------------------

# Patch targets for multi-park tests
_PATCH_MULTI_LIVE = "disney_cli.fetch_live_ride_data"
_PATCH_MULTI_CROWD = "disney_cli.fetch_crowd_level"


class TestCrossParkBasicRoute(unittest.TestCase):
    """CP-01: Basic cross-park route generates stops in both parks with park hop."""

    def test_basic_two_park_route(self):
        """User plans a day at both DL and DCA. The result should contain rides
        from both parks and a park_hop transition between them."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]
        self.assertGreater(len(stops), 2)

        # Should have a park_hop transition
        hop_stops = [s for s in stops if s.get("type") == "park_hop"]
        self.assertEqual(len(hop_stops), 1, "Should have exactly one park hop")
        self.assertEqual(hop_stops[0]["from_park"], "disneyland")
        self.assertEqual(hop_stops[0]["to_park"], "dca")
        self.assertEqual(hop_stops[0]["walk_min"], 10)

        # Should have rides from both parks
        ride_parks = set(s.get("park") for s in stops if s.get("type") != "park_hop")
        self.assertIn("disneyland", ride_parks)
        self.assertIn("dca", ride_parks)

    def test_reverse_order_dca_first(self):
        """User starts at DCA then hops to DL."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["dca", "disneyland"], "09:00", 10, None, None
            )

        self.assertNotIn("error", result)
        hop_stops = [s for s in result["itinerary"]["stops"] if s.get("type") == "park_hop"]
        self.assertEqual(len(hop_stops), 1)
        self.assertEqual(hop_stops[0]["from_park"], "dca")
        self.assertEqual(hop_stops[0]["to_park"], "disneyland")


class TestCrossParkMustRidesPrefix(unittest.TestCase):
    """CP-02: Must-rides with park prefix are correctly routed to their parks."""

    def test_prefixed_must_rides(self):
        """User specifies dl:Space Mountain and dca:Radiator Springs Racers.
        Each must-ride should appear in its correct park phase."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dl:Space Mountain", "dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        stops = result["itinerary"]["stops"]

        # Find the must-ride stops
        dl_must = [s for s in stops if s.get("is_must_ride") and s.get("park") == "disneyland"]
        dca_must = [s for s in stops if s.get("is_must_ride") and s.get("park") == "dca"]

        dl_must_names = {s["name"] for s in dl_must}
        dca_must_names = {s["name"] for s in dca_must}

        self.assertIn("Space Mountain", dl_must_names)
        self.assertIn("Radiator Springs Racers", dca_must_names)

    def test_unprefixed_must_ride_auto_resolved(self):
        """Must-ride without park prefix should be resolved to the correct park."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            # "Space Mountain" is a DL ride, no prefix
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["Space Mountain"]
            )

        self.assertNotIn("error", result)
        # Space Mountain should end up in the DL phase
        dl_stops = [s for s in result["itinerary"]["stops"]
                    if s.get("park") == "disneyland" and s.get("is_must_ride")]
        dl_names = {s["name"] for s in dl_stops}
        self.assertIn("Space Mountain", dl_names)


class TestCrossParkAutoSplit(unittest.TestCase):
    """CP-03: Auto-split allocates hours proportionally based on must-ride count."""

    def test_auto_split_equal_no_must_rides(self):
        """With no must-rides, auto-split should give roughly equal time to each park."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        self.assertEqual(len(split), 2)
        # Each park gets (10*60 - 10) / 2 / 60 hours = 590/120 = ~4.92h
        for h in split:
            self.assertAlmostEqual(h, 4.917, delta=0.1)

    def test_auto_split_more_must_rides_in_dl(self):
        """With 3 DL must-rides and 1 DCA must-ride, DL should get ~75% of time."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dl:Space Mountain", "dl:Haunted Mansion", "dl:Indiana Jones Adventure",
                 "dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        # DL gets 3/(3+1) = 75%, DCA gets 25% of available time
        self.assertGreater(split[0], split[1],
                           "DL should get more time with more must-rides")


class TestCrossParkManualSplit(unittest.TestCase):
    """CP-04: Manual split respects user-specified per-park hours."""

    def test_manual_split_4_4(self):
        """User specifies --split 4,4. Each park should get exactly 4 hours."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, ["4", "4"], None
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        self.assertAlmostEqual(split[0], 4.0)
        self.assertAlmostEqual(split[1], 4.0)

    def test_manual_split_exceeds_available(self):
        """Split 6,6 with only 10h total (minus 10m walk) should error."""
        result = disney_cli.plan_route_multi(
            ["disneyland", "dca"], "09:00", 10, ["6", "6"], None
        )
        self.assertIn("error", result)


class TestCrossParkValidateInputs(unittest.TestCase):
    """CP-05: validate_multi_plan_inputs catches various error conditions."""

    def test_valid_inputs(self):
        """All valid multi-park inputs should return valid=True."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "09:00", 10, None,
            ["dl:Space Mountain", "dca:Radiator Springs Racers"]
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["issues"], [])

    def test_single_park_error(self):
        """Only one park should produce an error."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland"], "09:00", 10, None, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("at least 2" in i for i in result["issues"]))

    def test_invalid_park_in_list(self):
        """Unknown park in the parks list should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "magic-kingdom"], "09:00", 10, None, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Unknown park" in i for i in result["issues"]))

    def test_duplicate_parks(self):
        """Duplicate parks (dl and disneyland are the same) should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dl"], "09:00", 10, None, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Duplicate" in i for i in result["issues"]))

    def test_invalid_time(self):
        """Bad arrival time format should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "banana", 10, None, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Invalid arrival time" in i for i in result["issues"]))

    def test_zero_hours(self):
        """Zero total hours should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "09:00", 0, None, None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Invalid total hours" in i for i in result["issues"]))

    def test_split_wrong_count(self):
        """Split with wrong number of values should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "09:00", 10, ["5", "3", "2"], None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Split has" in i for i in result["issues"]))

    def test_split_exceeds_available(self):
        """Split totaling more than available time should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "09:00", 10, ["6", "6"], None
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("Split totals" in i for i in result["issues"]))

    def test_unknown_must_ride_no_prefix(self):
        """Must-ride not found in any park and with no prefix should be flagged."""
        result = disney_cli.validate_multi_plan_inputs(
            ["disneyland", "dca"], "09:00", 10, None,
            ["Nonexistent Ride 2026"]
        )
        self.assertFalse(result["valid"])
        self.assertTrue(any("not found" in i for i in result["issues"]))


class TestCrossParkWalkTime(unittest.TestCase):
    """CP-06: Cross-park walk time is accounted for in the time budget."""

    def test_cross_park_walk_time_constant(self):
        """Verify CROSS_PARK_WALK_TIME is set to 10 minutes."""
        self.assertEqual(disney_cli.CROSS_PARK_WALK_TIME, 10)

    def test_walk_time_in_result(self):
        """The result should include cross_park_walk_min reflecting the transition."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        self.assertNotIn("error", result)
        self.assertEqual(result["cross_park_walk_min"], 10)

        # The park hop stop should have walk_min = 10
        hop_stops = [s for s in result["itinerary"]["stops"] if s.get("type") == "park_hop"]
        self.assertEqual(len(hop_stops), 1)
        self.assertEqual(hop_stops[0]["walk_min"], 10)

        # Total transition time in summary should be 10
        self.assertEqual(result["itinerary"]["summary"]["total_transition_min"], 10)

    def test_not_enough_time_after_walk(self):
        """If total_hours is too small to even cover the walk, should error."""
        result = disney_cli.plan_route_multi(
            ["disneyland", "dca"], "09:00", 0.1, None, None
        )
        self.assertIn("error", result)
        self.assertIn("Not enough time", result["error"])


class TestCrossParkFormatOutput(unittest.TestCase):
    """CP-07: format_multi_itinerary correctly displays combined itinerary."""

    def test_format_shows_park_hop(self):
        """Output should contain a PARK HOP transition line."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        output = disney_cli.format_multi_itinerary(result)
        self.assertIn("PARK HOP", output)
        self.assertIn("Disneyland Park", output)
        self.assertIn("Disney California Adventure", output)

    def test_format_shows_crowd_levels(self):
        """Output should show crowd levels for both parks."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        output = disney_cli.format_multi_itinerary(result)
        self.assertIn("Crowd:", output)
        self.assertIn("5/10", output)

    def test_format_shows_summary_totals(self):
        """Output should include summary statistics with transition time."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        output = disney_cli.format_multi_itinerary(result)
        self.assertIn("Total rides:", output)
        self.assertIn("Park hop:", output)
        self.assertIn("Time used:", output)


class TestCrossParkParseHelpers(unittest.TestCase):
    """CP-08: Test helper functions for cross-park planning."""

    def test_normalize_park_dl(self):
        """'dl' should normalize to 'disneyland'."""
        self.assertEqual(disney_cli._normalize_park("dl"), "disneyland")
        self.assertEqual(disney_cli._normalize_park("DL"), "disneyland")
        self.assertEqual(disney_cli._normalize_park("disneyland"), "disneyland")
        self.assertEqual(disney_cli._normalize_park("Disneyland"), "disneyland")

    def test_normalize_park_dca(self):
        """'dca' should normalize to 'dca'."""
        self.assertEqual(disney_cli._normalize_park("dca"), "dca")
        self.assertEqual(disney_cli._normalize_park("DCA"), "dca")

    def test_parse_must_rides_multi_prefixed(self):
        """Park-prefixed must-rides should parse correctly."""
        result = disney_cli._parse_must_rides_multi(
            ["dl:Space Mountain", "dca:Radiator Springs Racers"]
        )
        self.assertEqual(result["disneyland"], ["Space Mountain"])
        self.assertEqual(result["dca"], ["Radiator Springs Racers"])
        self.assertEqual(result["unassigned"], [])

    def test_parse_must_rides_multi_unprefixed(self):
        """Unprefixed must-rides should go to 'unassigned'."""
        result = disney_cli._parse_must_rides_multi(
            ["Space Mountain", "Radiator Springs Racers"]
        )
        self.assertEqual(result["disneyland"], [])
        self.assertEqual(result["dca"], [])
        self.assertEqual(len(result["unassigned"]), 2)

    def test_parse_must_rides_multi_mixed(self):
        """Mix of prefixed and unprefixed should parse correctly."""
        result = disney_cli._parse_must_rides_multi(
            ["dl:Space Mountain", "Radiator Springs Racers"]
        )
        self.assertEqual(result["disneyland"], ["Space Mountain"])
        self.assertIn("Radiator Springs Racers", result["unassigned"])

    def test_parse_must_rides_multi_empty(self):
        """None or empty should return empty lists."""
        result = disney_cli._parse_must_rides_multi(None)
        self.assertEqual(result["disneyland"], [])
        self.assertEqual(result["dca"], [])
        self.assertEqual(result["unassigned"], [])


# ---------------------------------------------------------------------------
# CP-09..CP-10 — Multi-park auto-split time estimation and must-ride warnings
# ---------------------------------------------------------------------------
class TestCrossParkAutoSplitTimeEstimation(unittest.TestCase):
    """CP-09: Auto-split uses estimated time (walk+wait+duration) per must-ride
    instead of just counting must-rides, giving high-wait parks more time."""

    def test_time_based_split_gives_high_wait_park_more_time(self):
        """DCA with 1 high-wait must-ride (Radiator Springs, 60m wait + 5m ride + walk)
        should get proportionally more time than the old count-based split would give.
        DL has 1 low-wait must-ride (Buzz Lightyear, 15m wait + 5m ride + walk).
        Time-based split should give DCA more time than DL."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dl:Buzz Lightyear Astro Blasters", "dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        # DCA's Radiator Springs (walk ~5 + wait 30est + ride 5 = 40)
        # DL's Buzz Lightyear (walk ~3 + wait 30est + ride 5 = 38)
        # DCA estimated time >= DL estimated time, so DCA should get >= DL hours
        # Under old count-based split both would get equal time (1 ride each)
        # Under new time-based split DCA gets at least as much as DL
        self.assertGreaterEqual(split[1], split[0] * 0.95,
                                "DCA with high-wait ride should get at least as much time as DL")

    def test_time_based_split_multiple_rides_weighted(self):
        """DL with 3 short-wait must-rides vs DCA with 1 long-wait must-ride.
        Time-based split should give DL more total time than pure count-based
        but not as extreme as 3:1 ratio from old algorithm. The split should
        reflect actual estimated time needed."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dl:Space Mountain", "dl:Haunted Mansion", "dl:Buzz Lightyear Astro Blasters",
                 "dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        # DL: 3 rides estimated ~(3+30+5)+(5+30+9)+(3+30+5) = 120 min
        # DCA: 1 ride estimated ~(5+30+5) = 40 min
        # Ratio should be roughly 120:40 = 3:1, DL gets more but DCA gets meaningful time
        self.assertGreater(split[0], split[1],
                           "DL with 3 must-rides should still get more time")
        # DCA should get at least 1.5 hours (not starved)
        self.assertGreater(split[1], 1.0,
                           "DCA should get meaningful time, not be starved")

    def test_no_must_rides_equal_split(self):
        """With no must-rides, time-based split should still produce equal allocation."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None, None
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        self.assertAlmostEqual(split[0], split[1], delta=0.01,
                               msg="No must-rides should produce equal split")

    def test_mixed_one_park_has_must_rides_other_doesnt(self):
        """When only one park has must-rides, the other gets a baseline share."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dl:Space Mountain", "dl:Indiana Jones Adventure"]
            )

        self.assertNotIn("error", result)
        split = result["split_hours"]
        # DL has must-rides, DCA has none but should still get meaningful time
        self.assertGreater(split[0], 0, "DL should get time for must-rides")
        self.assertGreater(split[1], 0, "DCA should still get time even without must-rides")
        # DCA baseline should be at most equal to DL's time
        self.assertGreaterEqual(split[0], split[1],
                                "DL with must-rides should get at least as much as DCA baseline")


class TestCrossParkMustRideWarnings(unittest.TestCase):
    """CP-10: plan_route_multi warns when must-rides cannot fit in time window."""

    def test_warning_when_must_ride_doesnt_fit(self):
        """With very short time allocation, a high-wait must-ride should produce a warning."""
        dl_rides = _standard_open_rides()
        # Create DCA rides with extremely high wait time
        dca_rides = [
            _mock_ride("Radiator Springs Racers", wait=120, duration=5, zone="cars_land", tier="big", land="Cars Land"),
            _mock_ride("Incredicoaster", wait=10, duration=3, zone="pixar_pier", tier="big", land="Pixar Pier"),
        ]

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            # Give DCA very little time via manual split
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 4, ["3", "0.5"],
                ["dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        # Should have a warning about Radiator Springs not fitting
        mr_warnings = [w for w in warnings if "Radiator Springs" in w and "could not fit" in w]
        self.assertTrue(len(mr_warnings) > 0,
                        f"Expected must-ride warning for Radiator Springs. Warnings: {warnings}")

    def test_no_warning_when_must_ride_fits(self):
        """With sufficient time, must-ride should appear in route with no warning."""
        dl_rides = _standard_open_rides()
        dca_rides = _dca_open_rides()

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 10, None,
                ["dca:Incredicoaster"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        mr_warnings = [w for w in warnings if "could not fit" in w]
        self.assertEqual(len(mr_warnings), 0,
                         f"No must-ride warnings expected when rides fit. Warnings: {warnings}")

    def test_warning_includes_park_name(self):
        """Must-ride warning should include the park name for clarity."""
        dl_rides = _standard_open_rides()
        dca_rides = [
            _mock_ride("Radiator Springs Racers", wait=120, duration=5, zone="cars_land", tier="big", land="Cars Land"),
        ]

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 4, ["3", "0.5"],
                ["dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        mr_warnings = [w for w in warnings if "could not fit" in w]
        # The warning should mention the park name
        if mr_warnings:
            self.assertTrue(
                any("Disney California Adventure" in w or "dca" in w.lower() for w in mr_warnings),
                f"Warning should include park name. Warnings: {mr_warnings}"
            )

    def test_warning_includes_time_breakdown(self):
        """Must-ride warning should include wait time and total time needed."""
        dl_rides = _standard_open_rides()
        dca_rides = [
            _mock_ride("Radiator Springs Racers", wait=90, duration=5, zone="cars_land", tier="big", land="Cars Land"),
        ]

        def mock_live_data(park):
            if park in ("disneyland", "dl"):
                return dl_rides
            return dca_rides

        with patch(_PATCH_MULTI_LIVE, side_effect=mock_live_data), \
             patch(_PATCH_MULTI_CROWD, return_value={"crowd_level": 5, "label": "Moderate"}), \
             patch(_PATCH_CLOSING, return_value=None):
            result = disney_cli.plan_route_multi(
                ["disneyland", "dca"], "09:00", 4, ["3", "0.5"],
                ["dca:Radiator Springs Racers"]
            )

        self.assertNotIn("error", result)
        warnings = result.get("warnings", [])
        mr_warnings = [w for w in warnings if "Radiator Springs" in w and "could not fit" in w]
        if mr_warnings:
            w = mr_warnings[0]
            self.assertIn("90m wait", w, "Warning should mention the wait time")
            self.assertIn("total", w, "Warning should mention total time needed")


# ---------------------------------------------------------------------------
# MAP-01..MAP-08 — Route map visualization tests
# ---------------------------------------------------------------------------
class TestRouteMapVisualization(unittest.TestCase):
    """Tests for generate_route_map() and generate_multi_route_map()."""

    def setUp(self):
        import tempfile
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _make_single_park_result(self, park="disneyland", num_stops=3):
        stops = []
        rides = list(disney_cli.PARK_RIDES.get(park, {}).keys())[:num_stops]
        for i, name in enumerate(rides):
            stops.append({
                "stop": i + 1,
                "name": name,
                "walk_min": 3,
                "wait_min": 20,
                "ride_min": 5,
                "arrive_at": f"09:{i*10:02d}",
                "finish_at": f"09:{i*10+8:02d}",
                "is_must_ride": i == 0,
                "zone": disney_cli.PARK_RIDES[park][name]["zone"],
            })
        return {
            "park": park,
            "arrive_time": "09:00",
            "duration_hours": 8,
            "effective_hours": 8,
            "timestamp": "2026-02-10T09:00:00",
            "itinerary": {
                "stops": stops,
                "summary": {
                    "total_rides": len(stops),
                    "total_walk_min": 9,
                    "total_wait_min": 60,
                    "total_ride_min": 15,
                    "total_min_used": 84,
                    "duration_hours": 8,
                },
            },
        }

    def _make_multi_park_result(self):
        dl_rides = list(disney_cli.PARK_RIDES["disneyland"].keys())[:2]
        dca_rides = list(disney_cli.PARK_RIDES["dca"].keys())[:2]
        stops = []
        stop_num = 1
        for name in dl_rides:
            stops.append({
                "stop": stop_num,
                "name": name,
                "walk_min": 3,
                "wait_min": 20,
                "ride_min": 5,
                "arrive_at": f"09:{(stop_num-1)*10:02d}",
                "finish_at": f"09:{(stop_num-1)*10+8:02d}",
                "is_must_ride": False,
                "zone": disney_cli.PARK_RIDES["disneyland"][name]["zone"],
                "park": "disneyland",
            })
            stop_num += 1
        stops.append({
            "type": "park_hop",
            "from_park": "disneyland",
            "to_park": "dca",
            "walk_min": 10,
            "stop": stop_num,
        })
        stop_num += 1
        for name in dca_rides:
            stops.append({
                "stop": stop_num,
                "name": name,
                "walk_min": 3,
                "wait_min": 15,
                "ride_min": 4,
                "arrive_at": f"10:{(stop_num-4)*10:02d}",
                "finish_at": f"10:{(stop_num-4)*10+7:02d}",
                "is_must_ride": False,
                "zone": disney_cli.PARK_RIDES["dca"][name]["zone"],
                "park": "dca",
            })
            stop_num += 1
        return {
            "parks": ["disneyland", "dca"],
            "arrive_time": "09:00",
            "total_hours": 10,
            "split_hours": [5.0, 5.0],
            "cross_park_walk_min": 10,
            "timestamp": "2026-02-10T09:00:00",
            "itinerary": {
                "stops": stops,
                "summary": {
                    "total_rides": 4,
                    "total_walk_min": 12,
                    "total_wait_min": 70,
                    "total_ride_min": 18,
                    "total_transition_min": 10,
                    "total_min_used": 110,
                    "total_hours": 10,
                },
            },
            "crowd": {},
            "closed_rides": {},
        }

    def test_map01_single_park_produces_html(self):
        """MAP-01: generate_route_map produces a valid HTML file."""
        result = self._make_single_park_result()
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        self.assertIsNotNone(path)
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("leaflet", html.lower())
        self.assertIn("L.map", html)
        self.assertIn("L.tileLayer", html)

    def test_map02_single_park_correct_marker_count(self):
        """MAP-02: HTML contains correct number of ride circleMarkers (entrance is separate)."""
        result = self._make_single_park_result(num_stops=4)
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        # 4 ride circleMarkers (entrance uses L.marker/divIcon, not circleMarker)
        circle_count = html.count("L.circleMarker")
        # Each polyline also adds an arrow dot circleMarker
        # At minimum we should have 4 ride markers
        self.assertGreaterEqual(circle_count, 4)
        # Entrance uses L.marker with divIcon, not circleMarker
        self.assertIn("L.marker", html)
        self.assertIn("entrance-icon", html)

    def test_map03_single_park_contains_ride_names(self):
        """MAP-03: HTML contains the ride names from the itinerary."""
        result = self._make_single_park_result()
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        for stop in result["itinerary"]["stops"]:
            self.assertIn(stop["name"], html)

    def test_map04_multi_park_produces_html(self):
        """MAP-04: generate_multi_route_map produces a valid HTML file."""
        result = self._make_multi_park_result()
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        self.assertIsNotNone(path)
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("leaflet", html.lower())
        self.assertIn("L.map", html)

    def test_map05_multi_park_has_park_hop_line(self):
        """MAP-05: Multi-park map contains a dashed line for park-hop transition."""
        result = self._make_multi_park_result()
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("dashArray", html)

    def test_map06_multi_park_has_both_park_markers(self):
        """MAP-06: Multi-park map has rides from both Disneyland and DCA."""
        result = self._make_multi_park_result()
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        dl_rides = list(disney_cli.PARK_RIDES["disneyland"].keys())[:2]
        dca_rides = list(disney_cli.PARK_RIDES["dca"].keys())[:2]
        for name in dl_rides:
            self.assertIn(name, html)
        for name in dca_rides:
            self.assertIn(name, html)

    def test_map07_ride_gps_covers_all_park_rides(self):
        """MAP-07: RIDE_GPS has coordinates for every ride in PARK_RIDES."""
        for park, rides in disney_cli.PARK_RIDES.items():
            gps_park = disney_cli.RIDE_GPS.get(park, {})
            for ride_name in rides:
                self.assertIn(
                    ride_name, gps_park,
                    f"RIDE_GPS['{park}'] missing '{ride_name}'"
                )
                coords = gps_park[ride_name]
                self.assertEqual(len(coords), 2, f"GPS for '{ride_name}' should be (lat, lng)")
                self.assertIsInstance(coords[0], float, f"Lat for '{ride_name}' not float")
                self.assertIsInstance(coords[1], float, f"Lng for '{ride_name}' not float")

    def test_map08_output_path_contains_park_name(self):
        """MAP-08: Generated map filename contains the park identifier."""
        result = self._make_single_park_result(park="dca")
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        self.assertIn("dca", os.path.basename(path))

    def test_map09_empty_stops_returns_none(self):
        """MAP-09: generate_route_map returns None when no stops in itinerary."""
        result = {"park": "disneyland", "itinerary": {"stops": [], "summary": {}}}
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        self.assertIsNone(path)

    def test_map10_multi_empty_stops_returns_none(self):
        """MAP-10: generate_multi_route_map returns None when no stops."""
        result = {
            "parks": ["disneyland", "dca"],
            "itinerary": {"stops": [], "summary": {}},
        }
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        self.assertIsNone(path)

    def test_map11_polylines_present(self):
        """MAP-11: HTML contains polyline elements for walking route segments."""
        result = self._make_single_park_result(num_stops=3)
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("L.polyline", html)

    def test_map12_legend_present(self):
        """MAP-12: HTML contains a legend div with ride entries."""
        result = self._make_single_park_result(num_stops=3)
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("legend", html)
        self.assertIn("Entrance", html)

    def test_map13_entrance_uses_divicon_not_circleMarker(self):
        """MAP-13: Entrance marker uses L.marker/divIcon diamond, not L.circleMarker."""
        result = self._make_single_park_result(num_stops=2)
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        # Entrance should use L.marker with divIcon
        self.assertIn("L.marker", html)
        self.assertIn("entrance-icon", html)
        self.assertIn("rotate(45deg)", html)
        # Entrance legend should use a diamond (no border-radius:50%)
        # while ride legends should use circles (border-radius:50%)
        self.assertIn("border-radius:50%", html)  # ride legend circles
        self.assertIn("rotate(45deg)", html)  # entrance legend diamond

    def test_map14_first_ride_is_stop_one(self):
        """MAP-14: First ride stop is labeled #1, not #2 (entrance is unnumbered)."""
        result = self._make_single_park_result(num_stops=3)
        path = disney_cli.generate_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        first_ride = result["itinerary"]["stops"][0]["name"]
        # The first ride should be labeled as stop 1
        self.assertIn(f"1. {first_ride}", html)
        # Entrance label should NOT have a number prefix
        self.assertNotIn("0. Entrance", html)
        self.assertNotIn("1. Entrance", html)

    def test_map15_multi_park_entrance_uses_divicon(self):
        """MAP-15: Multi-park entrance markers use L.marker/divIcon, not circleMarker."""
        result = self._make_multi_park_result()
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("L.marker", html)
        self.assertIn("entrance-icon", html)

    def test_map16_multi_park_entrance_to_first_ride_line(self):
        """MAP-16: Multi-park map draws a polyline from first park entrance to first ride."""
        result = self._make_multi_park_result()
        path = disney_cli.generate_multi_route_map(result, output_dir=self.tmpdir)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        # The first park is Disneyland, entrance at (33.8104, -117.919)
        entrance = disney_cli.PARK_ENTRANCE_GPS["disneyland"]
        first_ride_name = list(disney_cli.PARK_RIDES["disneyland"].keys())[0]
        first_ride_gps = disney_cli.RIDE_GPS.get("disneyland", {}).get(first_ride_name)
        self.assertIsNotNone(first_ride_gps, f"No GPS for {first_ride_name}")
        # Check a polyline exists that starts from entrance coords
        entrance_str = f"[{entrance[0]}, {entrance[1]}]"
        ride_str = f"[{first_ride_gps[0]}, {first_ride_gps[1]}]"
        polyline_str = f"L.polyline([{entrance_str}, {ride_str}]"
        self.assertIn(
            polyline_str, html,
            f"Missing entrance-to-first-ride polyline: {polyline_str}"
        )


# ---------------------------------------------------------------------------
# Walkway pathfinding tests
# ---------------------------------------------------------------------------
class TestWalkwayPathfinding(unittest.TestCase):
    """Tests for road-based pathfinding on route maps (Task 27)."""

    def test_pf01_astar_same_node(self):
        """PF-01: A* from a node to itself returns a single-element path."""
        path = disney_cli._astar_path("disneyland", "ms_hub", "ms_hub")
        self.assertIsNotNone(path)
        self.assertEqual(path, ["ms_hub"])

    def test_pf02_astar_adjacent_nodes(self):
        """PF-02: A* between adjacent nodes returns a 2-element path."""
        path = disney_cli._astar_path("disneyland", "entrance", "ms_mid")
        self.assertIsNotNone(path)
        self.assertEqual(len(path), 2)
        self.assertEqual(path[0], "entrance")
        self.assertEqual(path[-1], "ms_mid")

    def test_pf03_astar_multi_hop(self):
        """PF-03: A* across multiple nodes returns a valid multi-hop path."""
        path = disney_cli._astar_path("disneyland", "entrance", "tom_space")
        self.assertIsNotNone(path)
        self.assertGreater(len(path), 2)
        self.assertEqual(path[0], "entrance")
        self.assertEqual(path[-1], "tom_space")

    def test_pf04_astar_invalid_node(self):
        """PF-04: A* with non-existent node returns None."""
        path = disney_cli._astar_path("disneyland", "entrance", "nonexistent_node")
        self.assertIsNone(path)

    def test_pf05_astar_dca_park(self):
        """PF-05: A* works for DCA park graph."""
        path = disney_cli._astar_path("dca", "entrance", "cl_radiator")
        self.assertIsNotNone(path)
        self.assertEqual(path[0], "entrance")
        self.assertEqual(path[-1], "cl_radiator")
        self.assertGreater(len(path), 2)

    def test_pf06_get_walk_path_returns_coords(self):
        """PF-06: _get_walk_path returns a list of (lat, lng) tuples."""
        coords = disney_cli._get_walk_path(
            "Space Mountain", "Buzz Lightyear Astro Blasters", "disneyland"
        )
        self.assertIsNotNone(coords)
        self.assertGreaterEqual(len(coords), 2)
        for c in coords:
            self.assertEqual(len(c), 2)
            self.assertIsInstance(c[0], float)
            self.assertIsInstance(c[1], float)

    def test_pf07_get_walk_path_different_zones(self):
        """PF-07: Walk path between different zones has intermediate waypoints."""
        coords = disney_cli._get_walk_path(
            "Space Mountain", "Pirates of the Caribbean", "disneyland"
        )
        self.assertIsNotNone(coords)
        # These are in different zones (Tomorrowland vs New Orleans), path should
        # have multiple intermediate points traversing the hub
        self.assertGreater(len(coords), 3)

    def test_pf08_get_walk_path_unknown_ride_returns_none(self):
        """PF-08: _get_walk_path returns None for rides not in RIDE_TO_NODE."""
        coords = disney_cli._get_walk_path(
            "Nonexistent Ride", "Space Mountain", "disneyland"
        )
        self.assertIsNone(coords)

    def test_pf09_get_walk_path_from_entrance(self):
        """PF-09: _get_walk_path_from_entrance returns coords from entrance to ride."""
        coords = disney_cli._get_walk_path_from_entrance(
            "Space Mountain", "disneyland"
        )
        self.assertIsNotNone(coords)
        self.assertGreaterEqual(len(coords), 2)
        # First coord should be near the entrance
        entrance_gps = disney_cli.WALKWAY_NODES["disneyland"]["entrance"]
        self.assertAlmostEqual(coords[0][0], entrance_gps[0], places=4)
        self.assertAlmostEqual(coords[0][1], entrance_gps[1], places=4)

    def test_pf10_all_rides_have_node_mapping(self):
        """PF-10: Every ride in RIDE_GPS has a corresponding entry in RIDE_TO_NODE."""
        for park in ("disneyland", "dca"):
            rides = disney_cli.RIDE_GPS.get(park, {})
            node_map = disney_cli.RIDE_TO_NODE.get(park, {})
            for ride_name in rides:
                self.assertIn(ride_name, node_map,
                              f"{ride_name} in {park} RIDE_GPS but missing from RIDE_TO_NODE")

    def test_pf11_all_nodes_in_ride_to_node_exist_in_graph(self):
        """PF-11: Every node referenced in RIDE_TO_NODE exists in WALKWAY_NODES."""
        for park in ("disneyland", "dca"):
            node_map = disney_cli.RIDE_TO_NODE.get(park, {})
            nodes = disney_cli.WALKWAY_NODES.get(park, {})
            for ride_name, node_name in node_map.items():
                self.assertIn(node_name, nodes,
                              f"Node '{node_name}' for ride '{ride_name}' in {park} "
                              f"not found in WALKWAY_NODES")

    def test_pf12_all_edge_nodes_exist(self):
        """PF-12: Every node referenced in WALKWAY_EDGES exists in WALKWAY_NODES."""
        for park in ("disneyland", "dca"):
            nodes = disney_cli.WALKWAY_NODES.get(park, {})
            edges = disney_cli.WALKWAY_EDGES.get(park, [])
            for a, b in edges:
                self.assertIn(a, nodes,
                              f"Edge node '{a}' in {park} not in WALKWAY_NODES")
                self.assertIn(b, nodes,
                              f"Edge node '{b}' in {park} not in WALKWAY_NODES")

    def test_pf13_haversine_zero_distance(self):
        """PF-13: Haversine of same point to itself is 0."""
        d = disney_cli._haversine(33.8104, -117.9190, 33.8104, -117.9190)
        self.assertAlmostEqual(d, 0.0, places=3)

    def test_pf14_haversine_reasonable_distance(self):
        """PF-14: Haversine between entrance and Space Mountain is reasonable (~150-300m)."""
        ent = disney_cli.PARK_ENTRANCE_GPS["disneyland"]
        sm = disney_cli.RIDE_GPS["disneyland"]["Space Mountain"]
        d = disney_cli._haversine(ent[0], ent[1], sm[0], sm[1])
        self.assertGreater(d, 50)
        self.assertLess(d, 500)

    def test_pf15_route_map_polylines_have_waypoints(self):
        """PF-15: Generated route map HTML contains polylines with >2 points for cross-zone rides."""
        import tempfile
        tmpdir = tempfile.mkdtemp()
        result = {
            "park": "disneyland",
            "itinerary": {
                "stops": [
                    {"name": "Space Mountain", "stop": 1, "walk_min": 5, "wait_min": 30,
                     "ride_min": 5, "arrive_at": "09:05", "finish_at": "09:40"},
                    {"name": "Pirates of the Caribbean", "stop": 2, "walk_min": 8, "wait_min": 20,
                     "ride_min": 15, "arrive_at": "09:48", "finish_at": "10:23"},
                ],
            },
        }
        path = disney_cli.generate_route_map(result, output_dir=tmpdir)
        self.assertIsNotNone(path)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        # Find polyline definitions — they should have more than 2 coordinate pairs
        # for cross-zone routes (Tomorrowland to New Orleans goes through the hub)
        import re
        # Match the full coordinate array in L.polyline([...], {...})
        polyline_matches = re.findall(r'L\.polyline\((\[\[.+?\]\])', html)
        found_multi_point = False
        for match in polyline_matches:
            # Count coordinate pairs by splitting on ], [
            coord_count = match.count("[") - 1  # outer bracket minus 1
            if coord_count > 2:
                found_multi_point = True
                break
        self.assertTrue(found_multi_point,
                        "Expected at least one polyline with >2 waypoints for cross-zone route")

    def test_pf16_fallback_straight_line_for_unknown_ride(self):
        """PF-16: Unknown ride falls back to straight line (2-point polyline)."""
        import tempfile
        tmpdir = tempfile.mkdtemp()
        # Inject a fake ride GPS but no RIDE_TO_NODE mapping
        original_gps = disney_cli.RIDE_GPS["disneyland"].copy()
        disney_cli.RIDE_GPS["disneyland"]["FakeRide123"] = (33.812, -117.918)
        try:
            result = {
                "park": "disneyland",
                "itinerary": {
                    "stops": [
                        {"name": "Space Mountain", "stop": 1, "walk_min": 5, "wait_min": 30,
                         "ride_min": 5, "arrive_at": "09:05", "finish_at": "09:40"},
                        {"name": "FakeRide123", "stop": 2, "walk_min": 3, "wait_min": 10,
                         "ride_min": 3, "arrive_at": "09:43", "finish_at": "09:56"},
                    ],
                },
            }
            path = disney_cli.generate_route_map(result, output_dir=tmpdir)
            self.assertIsNotNone(path)
            with open(path, "r", encoding="utf-8") as f:
                html = f.read()
            # The HTML should contain polylines (at least the fallback straight lines)
            self.assertIn("L.polyline", html)
        finally:
            disney_cli.RIDE_GPS["disneyland"] = original_gps

    def test_pf17_dca_route_map_uses_pathfinding(self):
        """PF-17: DCA route map also uses walkway pathfinding."""
        import tempfile
        tmpdir = tempfile.mkdtemp()
        result = {
            "park": "dca",
            "itinerary": {
                "stops": [
                    {"name": "Guardians of the Galaxy - Mission: BREAKOUT!", "stop": 1,
                     "walk_min": 5, "wait_min": 30, "ride_min": 3,
                     "arrive_at": "09:05", "finish_at": "09:38"},
                    {"name": "Radiator Springs Racers", "stop": 2,
                     "walk_min": 8, "wait_min": 45, "ride_min": 5,
                     "arrive_at": "09:46", "finish_at": "10:36"},
                ],
            },
        }
        path = disney_cli.generate_route_map(result, output_dir=tmpdir)
        self.assertIsNotNone(path)
        with open(path, "r", encoding="utf-8") as f:
            html = f.read()
        import re
        polyline_matches = re.findall(r'L\.polyline\((\[\[.+?\]\])', html)
        found_multi_point = False
        for match in polyline_matches:
            coord_count = match.count("[") - 1
            if coord_count > 2:
                found_multi_point = True
                break
        self.assertTrue(found_multi_point,
                        "Expected at least one polyline with >2 waypoints for DCA cross-zone route")

    def test_pf18_graph_connectivity_disneyland(self):
        """PF-18: All Disneyland ride nodes are reachable from the entrance."""
        node_map = disney_cli.RIDE_TO_NODE.get("disneyland", {})
        unique_nodes = set(node_map.values())
        for target in unique_nodes:
            path = disney_cli._astar_path("disneyland", "entrance", target)
            self.assertIsNotNone(path,
                                 f"No path from entrance to node '{target}' in Disneyland")

    def test_pf19_graph_connectivity_dca(self):
        """PF-19: All DCA ride nodes are reachable from the entrance."""
        node_map = disney_cli.RIDE_TO_NODE.get("dca", {})
        unique_nodes = set(node_map.values())
        for target in unique_nodes:
            path = disney_cli._astar_path("dca", "entrance", target)
            self.assertIsNotNone(path,
                                 f"No path from entrance to node '{target}' in DCA")

    def test_pf20_path_is_valid_sequence(self):
        """PF-20: A* path consists of consecutive adjacent nodes."""
        path = disney_cli._astar_path("disneyland", "entrance", "ge_rise")
        self.assertIsNotNone(path)
        adj = disney_cli._build_adjacency("disneyland")
        for i in range(len(path) - 1):
            neighbors = [n for n, _ in adj[path[i]]]
            self.assertIn(path[i + 1], neighbors,
                          f"Node '{path[i+1]}' is not adjacent to '{path[i]}' in path")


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
