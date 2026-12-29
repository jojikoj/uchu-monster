"""金額帯、除外条件、年度の期間を変えたときに表示値の見直しを促す。"""
import csv
import unittest
from copy import deepcopy
from io import StringIO

from gen import contract_stats as stats
from gen import awards, industry


class StatisticsTest(unittest.TestCase):
    def setUp(self):
        self.contracts = awards.load(industry.directory()["companies"])
        self.data = stats.load(self.contracts)

    def test_article_values_and_bands(self):
        self.assertEqual(self.data["stats"]["rows"], 5803)
        self.assertEqual(self.data["stats"]["count"], 2395)
        periods = self.data["years"]["2026"]["periods"]
        self.assertEqual(periods["all"]["median"], 11134800)
        self.assertEqual(periods["8"]["median"], 10115991.5)
        self.assertEqual([periods["4"][k] for k in ("median", "count", "below", "ratio")],
                         [17259000, 156, 49, "31.4"])
        self.assertEqual([periods["non_april"][k] for k in ("median", "count", "below", "ratio")],
                         [7832500, 150, 92, "61.3"])
        for year, detail in self.data["years"].items():
            values = detail["periods"]
            self.assertGreater(values["4"]["median"], values["non_april"]["median"], year)

    def test_inconsistent_totals(self):
        for key in ("count", "change", "unit", "negative", "zero", "rows", "comprehensive"):
            periods = deepcopy(self.data["years"]["2022"]["periods"])
            periods["4"][key] += 1
            with self.assertRaises(ValueError):
                stats.validate("2022", periods)
        self.contracts["summary"]["8"]["median"] = 10115991
        with self.assertRaises(ValueError):
            stats.load(self.contracts)

    def test_csv_months_do_not_overlap(self):
        from datetime import date, timedelta
        first, second = self.data["files"]
        m = list(csv.DictReader(StringIO(stats.export(self.data, first))))
        agg = list(csv.DictReader(StringIO(stats.export(self.data, second))))
        self.assertEqual((len(m), len(agg)), (35, 15))
        for year in range(2022, 2027):
            rows = [r for r in m if r["年度"] == str(year)]
            start = date(year, 4, 1)
            for r in rows:
                self.assertEqual(r["契約日_開始"], start.isoformat())
                start = date.fromisoformat(r["契約日_終了"]) + timedelta(days=1)
                self.assertTrue(r["原表URL"].endswith(f"zui{year}nendo.pdf"))
                self.assertTrue(all(not v.startswith(("=", "@", "-", "+")) for v in r.values()))
            self.assertEqual(start, date(year, 10, 31))
            for a in (x for x in agg if x["年度"] == str(year)):
                subset = [x for x in rows if a["契約日_開始"] <= x["契約日_開始"] <= a["契約日_終了"]]
                self.assertEqual(sum(int(x["対象行数"]) for x in subset), int(a["対象行数"]))
        self.assertEqual([r["金額中央値_円"] for r in m if r["契約日_開始"] == "2026-08-01"], ["10115991.5"])

    def test_dataset_downloads(self):
        ld = stats.schema(self.data)
        self.assertEqual(ld["@type"], "Dataset")
        self.assertEqual(len(ld["isBasedOn"]), 5)
        self.assertEqual(len(ld["distribution"]), 2)
        for item in ld["distribution"]:
            self.assertEqual(item["encodingFormat"], "text/csv")
            self.assertTrue(item["contentUrl"].startswith(ld["url"]))
            self.assertTrue(item["contentUrl"].endswith(".csv"))
