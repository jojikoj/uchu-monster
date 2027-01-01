"""企業間の案件・役割・発表の順序と、出力する資料の整合。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gen import config, deals, industry


class DealsTest(unittest.TestCase):
    def setUp(self):
        companies = industry.directory()["companies"]
        self.products = industry.catalog(companies)["rows"]
        self.firms = {c["id"]: c for c in companies}
        self.sectors = {s["id"]: s for s in industry.read("sector_map")}
        self.articles = {k: {"img": v} for k, v in industry.read("guide_images")["guides"].items()}
        self.src = industry.read("deals")
        self.cases = {r["id"]: r for r in self.src["rows"]}

    def prepare(self):
        with patch.object(industry, "read", return_value=self.src):
            return deals.prepare(self.firms, self.sectors, self.products, self.articles)

    def test_reciprocal_roles_and_distinct_affiliates(self):
        hub = self.prepare()
        participants = {f["id"]: f["records"] for f in hub["firms"]}
        self.assertEqual(2 * len(hub["rows"]), sum(map(len, participants.values())))
        for firm, records in participants.items():
            if firm in self.firms:
                self.assertEqual(self.firms[firm]["deals"], records)
            for record in records:
                r = self.cases[record["id"]]
                self.assertIn(r, self.sectors[r["sector"]]["deals"])
                by_id = {p["id"]: p for p in r["parties"]}
                party = by_id.pop(firm)
                self.assertEqual(record["role"], party["role"])
                self.assertEqual(record["partner"], next(iter(by_id.values()))["name"])
        us = "alpine-transport"
        self.assertIn(us, {r["id"] for r in participants["ispace-us"]})
        self.assertNotIn(us, {r["id"] for r in self.firms["ispace"]["deals"]})
        self.assertGreater(len({r["role"] for r in participants["mhi"]}), 1)

    def test_csv_one_row_per_case_and_all_sources(self):
        hub = self.prepare()
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            deals.write(hub)
            with (Path(tmp) / deals.FILE).open(encoding="utf-8-sig", newline="") as f:
                records = list(csv.DictReader(f))
        self.assertEqual(len(self.cases), len(records))
        self.assertEqual([r["date"] for r in hub["rows"]],
                         sorted([r["refs"][-1]["date"] for r in self.cases.values()], reverse=True))
        for line in records:
            self.assertEqual(list(line), hub["headers"])
            self.assertNotIn(None, line.values())
            case = self.cases[line["UCHU"].split("#")[1]]
            self.assertEqual(line["公表された段階"], case["stage"])
            self.assertEqual(line["案件"], case["title"])
            self.assertEqual([v for k, v in line.items() if k.startswith("出典") and v],
                             [x["url"] for x in case["refs"]])
            for j, ref in enumerate(case["refs"], 1):
                self.assertEqual(line[f"公表日{j}"], ref["date"])
        self.assertEqual(self.cases["h3-springs"]["date"], "")
        self.assertEqual(self.cases["al-lab-pbh"]["stage"], "合意解約")
        self.assertEqual(self.cases["al-lab-pbh"]["date"], "2026-12-18")

    def test_mixed_manufacturer(self):
        self.cases["pbr-10-bus"]["product"] = "yaoki-cfrp"
        with self.assertRaisesRegex(ValueError, "製品と企業"):
            self.prepare()

    def test_wrong_stage(self):
        self.cases["al-lab-pbh"]["stage"] = "契約・受注"
        with self.assertRaisesRegex(ValueError, "解約の前後"):
            self.prepare()

    def test_missing_conclusion(self):
        self.cases["al-lab-pbh"]["refs"].pop()
        with self.assertRaisesRegex(ValueError, "解約の前後"):
            self.prepare()

    def test_event_out_of_sequence(self):
        self.cases["warp01"]["refs"].reverse()
        with self.assertRaisesRegex(ValueError, "発表日順"):
            self.prepare()

    def test_empty_date_in_sequence(self):
        self.cases["warp01"]["refs"][1]["date"] = ""
        with self.assertRaisesRegex(ValueError, "発表日順"):
            self.prepare()

    def test_future_ref(self):
        self.cases["warp01"]["refs"][-1]["date"] = "2099-01-01"
        with self.assertRaisesRegex(ValueError, "発表日順"):
            self.prepare()

    def test_duplicate_ref(self):
        refs = self.cases["warp01"]["refs"]
        refs.append(refs[-1])
        with self.assertRaisesRegex(ValueError, "重複掲載"):
            self.prepare()

    def test_same_party(self):
        self.cases["warp01"]["right"] = self.cases["warp01"]["left"]
        with self.assertRaisesRegex(ValueError, "関連企業"):
            self.prepare()
