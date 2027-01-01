"""公表機数・打ち上げ機数・到達機数は混ぜない。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gen import config, fleet, industry


class FleetTest(unittest.TestCase):
    def setUp(self):
        self.doc = industry.read("fleet")
        for g in self.doc["firms"]:
            g["name"] = g["id"]
        self.rows = fleet.ledger(self.doc)

    def test_time_and_metric(self):
        for f, expected in zip(self.doc["firms"], (13, 10, 4)):
            self.assertEqual(sum(u["included"] for u in f["units"]), expected)
        self.assertEqual(len(self.rows), 45)
        self.assertEqual(sum(r["reached"]=="成功" for r in self.rows), 43)
        self.assertEqual(sum(r["year"]=="2026" for r in self.rows), 18)
        units = {x["id"]:x for x in self.rows}
        self.assertEqual(units["strix-no-14"]["inside"], "基準日後の打ち上げ")
        self.assertEqual(units["strix-no-8"]["date"], "2026-03-21")
        self.assertEqual(units["qps-19"]["inside"], "算入")
        self.assertEqual(units["qps-19"]["stage"], "初期運用・検証")
        self.assertLess(units["qps-20"]["date"], units["qps-19"]["date"])
        self.assertEqual({r["id"] for r in self.rows if r["stage"]=="通信に不具合"},
                         {"grus-3b","grus-3e","grus-3f","grus-3g"})

    def test_block_early_inclusion(self):
        g = self.doc["firms"][1]
        g["units"][-1]["included"], g["count"] = True, 11
        with self.assertRaises(ValueError):
            fleet.ledger(self.doc)

    def test_block_failed_launch(self):
        g = self.doc["firms"][0]
        g["units"][2]["included"], g["count"] = True, 14
        with self.assertRaises(ValueError):
            fleet.ledger(self.doc)

    def test_block_double_count(self):
        g = self.doc["firms"][2]
        g["units"].append(g["units"][0].copy())
        g["count"] += 1
        with self.assertRaises(ValueError):
            fleet.ledger(self.doc)

    def test_publication_and_total(self):
        g = self.doc["firms"][2]
        g["count"] += 1
        with self.assertRaises(ValueError):
            fleet.ledger(self.doc)
        g["count"] -= 1
        g["released"] = "2026-07-31"
        with self.assertRaises(ValueError):
            fleet.ledger(self.doc)

    def test_csv_alignment(self):
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            fleet.write({"rows":self.rows, "checked":self.doc["checked"]})
            with (Path(tmp)/fleet.FILE).open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 45)
        for unit, r in zip(self.rows, rows):
            self.assertNotIn(None, r.values())
            self.assertEqual(unit["title"], r["衛星"])
            self.assertEqual(r["機数の資料"], unit["firm"]["metric"])
            self.assertTrue(r["UCHU"].endswith("#"+unit["id"]))
            self.assertEqual(r["軌道投入"], unit["reached"])
            self.assertEqual(r["公表機数への算入"]=="算入", unit["included"])
