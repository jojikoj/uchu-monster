"""統計の母集団・日付・値、業界地図の結び付けの検査。"""
import unittest
from datetime import datetime
from copy import deepcopy
from gen import config, industry, market, opportunities, tender_sources

class MarketTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 1, 9, tzinfo=config.JST)
        self.source = industry.read("market")

    def test_survey_has_a_real_gap(self):
        m = market.indicators(self.source)
        self.assertEqual(m["years"][-1]["total"], 383950)
        self.assertIsNone(m["years"][-2]["total"])
        self.assertEqual(m["previous"]["year"], 2022)
        self.assertEqual(m["change"], [-14098, -44555, -10086, 40543])
        self.assertEqual(sum(g["value"] for g in m["global_rows"]), 3030)
        self.assertEqual(m["years"][-1]["shares"][-1], "24.9")
        self.assertEqual(m["previous"]["shares"][-1], "13.8")

    def test_reject_bad_source_values(self):
        for name in ("japan", "global"):
            src = deepcopy(self.source)
            src[name][-1][-1] += 1
            with self.assertRaises(ValueError):
                market.indicators(src)

    def test_map_links_and_sources(self):
        directory = industry.directory()
        catalog = industry.catalog(directory["companies"])
        needs = opportunities.prepare(self.now)["needs"]
        sheets = market.sections(directory, catalog, needs)
        self.assertGreaterEqual(len(sheets), 7)
        self.assertEqual(len({s["id"] for s in sheets}), len(sheets))
        for s in sheets:
            self.assertGreaterEqual(len(s["players"]), 3)
            self.assertTrue(s["question"].endswith("か。"))
            self.assertTrue(s["source"].startswith("https://"))
            for item in s["needs"]:
                self.assertNotEqual(item["field"], "航空")

    def test_service_notice_only_while_announced_and_stale(self):
        state = {"procurement":{"sources":{"kkj":{"ok":False,"last_success":None}}}}
        for day, shown in [(3,True),(4,False)]:
            report = tender_sources.summarize(state, {}, self.now.replace(day=day))
            self.assertEqual(bool(report["rows"][1].get("maintenance")),shown)
            self.assertFalse(report["rows"][0].get("maintenance"))
        state["procurement"]["sources"]["kkj"] = {"ok":True, "last_success": self.now.isoformat()}
        self.assertFalse(tender_sources.summarize(state, {}, self.now)["rows"][1].get("maintenance"))
