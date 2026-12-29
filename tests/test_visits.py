"""見学期限の境界、予備期間と予定、カレンダーの混在を検査する。"""
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gen import build, config, visits


def moment(t):
    return datetime.fromisoformat(t).replace(tzinfo=config.JST)


def launch(now="2026-12-31", **change):
    row = dict(slug="a", site="test", name="テスト", site_detail="試験場",
               window_start="2027-01-11T08:00:00+09:00", window_end="2027-01-11T10:00:00+09:00",
               reserve="1月12日〜2月28日", reserve_from="2027-01-12", reserve_until="2027-02-28T23:59:59+09:00",
               viewing={"deadline": {"label": "町民", "end": "2027-01-08T17:00:00+09:00", "url": "https://example.org/a"},
                        "other_deadlines": [{"key": "bus", "label": "バス", "end": "2027-01-10", "url": "https://example.org/b"}]})
    row.update(change)
    return build.prepare_japan_page(row, [], {}, moment(now))


class VisitTest(unittest.TestCase):
    def test_expiry_independent(self):
        item = launch("2027-01-10T23:59:59")
        self.assertTrue(item["visit_due"]["passed"])
        bus = item["visit_entries"][1]
        self.assertTrue(bus["day_only"])
        self.assertFalse(bus["passed"])
        self.assertEqual(bus["expires"], "2027-01-11T00:00:00+09:00")
        self.assertNotIn(":", bus["when"])
        self.assertTrue(launch("2027-01-11")["visit_entries"][1]["passed"])

    def test_chart_requires_fresh_window(self):
        sites = {"test": {"name": "試験場"}}
        c = visits.chart([launch()], sites)
        self.assertEqual(c["begin"], "2027-01-01")
        self.assertEqual(c["end"], "2027-02-28")
        self.assertEqual([m["name"] for m in c["ticks"]], ["1月", "2月"])
        self.assertLess(c["lines"][0]["mark"], c["lines"][0]["left"])
        expired = launch("2027-01-11T10:00:01")
        self.assertTrue(expired["changed"])
        self.assertNotIn("flight_file", expired)
        self.assertIsNone(visits.chart([expired], sites))
        with self.assertRaises(ValueError):
            launch(reserve_from="2027-01-10")
        with self.assertRaises(ValueError):
            launch(viewing={"deadline": {"end": "2027-01-12T10:00:00+09:00"}})
        with self.assertRaises(ValueError):
            launch(viewing={"deadline": {"end": "2027-01-10T15:00:00"}})
        with self.assertRaises(ValueError):
            launch(viewing={"deadline": {"end": "2027-01-10"},
                            "other_deadlines": [{"end": "2027-01-09"}]})

    def test_separate_files(self):
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            site = build.Site()
            site.now = moment("2026-12-31")
            site.write_ics([], [launch()])
            root = Path(tmp) / "calendar"
            def read(key):
                raw = (root / (key + ".ics")).read_bytes()
                self.assertLessEqual(max(map(len, raw.splitlines())), 75)
                return raw.decode().replace("\r\n ", "")
            for key in ("launch-a", "japan"):
                flight = read(key)
                self.assertEqual(flight.count("BEGIN:VEVENT"), 1)
                self.assertIn("DTSTART:20270110T230000Z", flight)
                self.assertIn("DTEND:20270111T010000Z", flight)
                self.assertNotIn("visit-", flight)
            self.assertIn("DTSTART:20270108T080000Z", read("visit-a"))
            day = read("visit-a-bus")
            self.assertIn("DTSTART;VALUE=DATE:20270110", day)
            self.assertIn("DTEND;VALUE=DATE:20270111", day)
            self.assertNotIn("DTSTART:", day)
            self.assertIn("時刻の記載なし", day)

    def test_do_not_offer_expired_dates(self):
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            site = build.Site()
            site.now = moment("2027-01-11T11:00:00")
            site.write_ics([], [launch("2027-01-11T11:00:00")])
            self.assertEqual(sorted(p.name for p in Path(tmp, "calendar").glob("*.ics")), ["japan.ics", "world.ics"])
