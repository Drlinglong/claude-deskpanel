import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import sources
from scenes import dusk, frontier, space
from scenes.common import _launch_eta, _moon_disc, font, launch_strip, sky_strip


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc).timestamp()


def load_sample():
    path = Path(__file__).with_name("fixtures") / "ll2-upcoming.json"
    return json.loads(path.read_text(encoding="utf-8"))


class LaunchTests(unittest.TestCase):
    def test_parse_saved_normal_response(self):
        self.assertEqual(sources.parse_launches(load_sample()), [
            dict(mission="Maiden Flight", rocket="Zéphyr", provider="LAT", location="Etlaq Spaceport",
                 net=utc(2026, 12, 31), status="TBD", webcast_live=False),
        ])

    def test_optional_fields_long_mission_and_terminal_statuses(self):
        original = load_sample()["results"][0]
        long_mission = "A very long mission title with multiple payloads aboard"
        launches = {"results": [
            dict(original, status={"id": 3}),
            dict(original, status={"id": 4}, net="2026-12-30T00:00:00Z"),
            dict(original, status={"id": 7}, net="2027-01-01T00:00:00Z"),
            dict(original, mission=None, pad=None, launch_service_provider=None, webcast_live=None,
                 name=f"Zéphyr | {long_mission}", status={"id": 8}),
        ]}
        upcoming, = sources.parse_launches(launches)
        self.assertTrue(upcoming["mission"].endswith("…"))
        self.assertLessEqual(len(upcoming["mission"]), 34)
        self.assertEqual((upcoming["location"], upcoming["provider"], upcoming["status"]), ("", "", "TBC"))
        self.assertIsNone(upcoming["webcast_live"])
        recent = sources.parse_launches(launches, finished=True)
        self.assertEqual([row["status"] for row in recent], ["Partial Failure", "Success", "Failure"])

    def test_expired_launches_filtered_unless_webcast_is_live(self):
        original = load_sample()["results"][0]
        live = dict(original, webcast_live=True)
        result, = sources.parse_launches({"results": [original, live]}, now=utc(2026, 12, 31, 0, 1))
        self.assertTrue(result["webcast_live"])

    def test_backoff_and_recovery(self):
        source = sources.LaunchSource()
        rate_limit = HTTPError(sources.LL2, 429, "Too Many Requests", {"Retry-After": "14400"}, None)
        with patch("sources.read_json", side_effect=[OSError("offline"), rate_limit, load_sample(), {"results": []}]) as read:
            with self.assertRaises(OSError):
                source.sample()
            self.assertEqual(source.delay, 3600)
            with self.assertRaises(HTTPError):
                source.sample()
            self.assertEqual(source.delay, 14400)
            with patch("sources.time.time", return_value=utc(2026, 12, 12)):
                value = source.sample()
            self.assertEqual(source.delay, 3600)
            self.assertEqual(len(value["upcoming"]), 1)
            self.assertEqual(value["recent"], [])
            self.assertEqual(read.call_count, 4)

    def test_countdown_and_expiry(self):
        now = 100000
        for seconds, expected in [(100800, "T-1d 04h"), (11520, "T-3h 12m"), (331, "T-05:31"), (0, None)]:
            with self.subTest(seconds=seconds):
                self.assertEqual(_launch_eta({"net": now + seconds}, now, now), expected)
        live = {"net": now - 30, "webcast_live": True}
        self.assertEqual(_launch_eta(live, now, now - 10), "LIVE")
        self.assertIsNone(_launch_eta(live, now, now - 3600))


class SkyTests(unittest.TestCase):
    def test_melbourne_sunrise_and_sunset(self):
        # Time and Date's Melbourne tables for June 21 and December 12, 2026.
        for day, expected in [(date(2026, 6, 21), ("07:35", "17:08")),
                              (date(2026, 12, 12), ("05:51", "20:35"))]:
            with self.subTest(day=day):
                sky = sources.daily_sky(day, -37.8136, 144.9631)
                for key, reference in zip(("sunrise", "sunset"), expected):
                    actual = datetime.strptime(sky[key], "%H:%M")
                    target = datetime.strptime(reference, "%H:%M")
                    self.assertLessEqual(abs(actual - target), timedelta(minutes=2))
                self.assertLess(sky["civil_dawn"], sky["sunrise"])
                self.assertLess(sky["solar_noon"], sky["golden_hour"])
                self.assertLess(sky["golden_hour"], sky["sunset"])
                self.assertLess(sky["sunset"], sky["civil_dusk"])

    def test_moon_phase_dates_and_no_event(self):
        # USNO: full Dec 24 01:28 UTC and new Dec 9 00:52 UTC.
        sky = sources.SkySource().sample(utc(2026, 12, 1))
        for key, reference in [("next_full_moon", date(2026, 12, 24)), ("next_new_moon", date(2026, 12, 9))]:
            self.assertLessEqual(abs(date.fromisoformat(sky[key]) - reference), timedelta(days=1))
        full = sources.moon_phase(utc(2026, 12, 24, 1, 28))
        self.assertEqual(full["moon_phase"], "Full Moon")
        self.assertGreaterEqual(full["moon_illumination"], 99)
        no_moonset = sources.daily_sky(date(2026, 6, 21), -37.8136, 144.9631)
        self.assertIsNone(no_moonset["moonset"])

    def test_melbourne_dst_and_cache_rollover(self):
        with patch("sources.MELBOURNE_ZONE", None):
            for day, before, after in [(3, "01:59 +1000", "03:00 +1100"), (4, "02:59 +1100", "02:00 +1000")]:
                month = 10 if day == 3 else 4
                transition = utc(2026, month, day, 16)
                self.assertEqual(sources.melbourne_time(transition - 60).strftime("%H:%M %z"), before)
                self.assertEqual(sources.melbourne_time(transition).strftime("%H:%M %z"), after)
            for day, hours in [(date(2026, 4, 5), 25), (date(2026, 10, 4), 23)]:
                self.assertEqual(sources.melbourne_midnight(day + timedelta(days=1)) -
                                 sources.melbourne_midnight(day), hours * 3600)
        sky = sources.SkySource()
        midnight = utc(2026, 12, 11, 13)
        old = sky.sample(midnight - 60)
        self.assertIs(sky.sample(midnight - 1), old)
        new = sky.sample(midnight)
        self.assertEqual((old["date"], new["date"]), ("2026-12-11", "2026-12-12"))
        self.assertIsNot(sky.sample(midnight + 60), new)


class RenderTests(unittest.TestCase):
    def test_scene_tapes_render_offline(self):
        for state in ({}, {"launches": None, "sky": None}, {"launches": sources.EMPTY_LAUNCHES, "sky": {}}):
            for scene, height in [(space, 55), (dusk, 55), (frontier, 52)]:
                with self.subTest(scene=scene.__name__, state=state):
                    tape = scene.TAPE
                    strip = tape["strip"](state)
                    self.assertEqual((tape["y"] + height, strip.height, strip.mode), (480, height, "RGBA"))
                    self.assertGreater(strip.width, 100)
                    if tape["pin"]:
                        pin = tape["pin"](state)
                        self.assertEqual(pin.size, (330, 55))
                        self.assertEqual(pin.getchannel("A").getextrema(), (255, 255))
        self.assertEqual(sky_strip({}, "#EBC88E", pin=False).height, 52)

    def test_countdown_rebuild_keeps_scroll_width(self):
        now = 100000
        state = {"launches": {"upcoming": [{"rocket": "Falcon 9", "net": now + 3601}]}}
        with patch("scenes.common.time.time", return_value=now):
            first = launch_strip(state, "#86F2E6")
        with patch("scenes.common.time.time", return_value=now + 5):
            second = launch_strip(state, "#86F2E6")
        self.assertEqual(first.size, second.size)
        self.assertNotEqual(first.tobytes(), second.tobytes())

    def test_southern_moon_and_cap_height(self):
        for waxing in (True, False):
            disc = _moon_disc(0.25, waxing, "#EBC88E")
            left, right = disc.getpixel((5, 17)), disc.getpixel((28, 17))
            self.assertEqual(left[0] > right[0], waxing)
        for size in (18, 22, 23, 25, 26):
            cap = font("md", size).getbbox("H")
            self.assertGreaterEqual(cap[3] - cap[1], 12)
