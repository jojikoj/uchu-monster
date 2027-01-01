"""撮影依頼の登録、撮影、データ生成、報告の区別。"""
from copy import deepcopy
from datetime import datetime
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import unittest

from gen import agenda, answers, build, config, industry


class SubmissionTest(unittest.TestCase):
    def test_require_consistent_dates_and_links(self):
        for group in answers.GROUPS:
            for r in industry.read("questions/" + group)["rows"]:
                self.assertEqual(len(r.get("dates", [])), len(r.get("calendars", [])), r["id"])

    def test_different_years(self):
        for when, active in [("2027-01-15T23:59", 2), ("2027-01-16T00:00", 1),
                             ("2029-03-31T23:59", 1), ("2029-04-01T00:00", 0)]:
            with self.subTest(when=when), TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
                now = datetime.fromisoformat(when).replace(tzinfo=config.JST)
                calls = agenda.call_dates(industry.read("space_dates")["calls"], now, build.Site._ics_esc)
                qs = [r for r in industry.read("questions/local")["rows"]
                      if r["id"] in ("municipal-data", "taiki-donation")]
                for row in qs:
                    answers.timeline(row, now)
                answers.attach_calendars({"local": {"rows": qs}}, {"rows": calls}, {"events": []})
                self.assertEqual(sum(bool(r["deadlines"][0]["calendar"]) for r in qs), active)


class ObservationTest(unittest.TestCase):
    def setUp(self):
        self.original = next(r["response_times"] for r in industry.read("questions/local")["rows"]
                             if r["id"] == "sar-flood")

    def test_elapsed_midnight(self):
        a, b = answers.response_times(self.original)["views"]
        self.assertEqual([r["data"]["minutes"] for r in a["rows"]], [164, 59, 642, 30])
        self.assertEqual([r["report"]["minutes"] for r in a["rows"]], [1491, 895, 788, 443])
        self.assertEqual([r["data"]["minutes"] for r in b["rows"]], [234, 292, 982, 372])
        self.assertEqual([r["report"]["minutes"] for r in b["rows"]], [1561, 1128, 1128, 785])
        self.assertEqual(b["rows"][0]["report"]["label"], "26時間1分")
        self.assertEqual(b["rows"][0]["report"]["width"], 100)

    def test_bad_order(self):
        bad = deepcopy(self.original)
        bad["report"] = bad["passes"][0][0]
        with self.assertRaises(ValueError):
            answers.response_times(bad)
