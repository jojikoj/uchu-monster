"""供試体と槽を混同しない。振動は取付台と方向、試算は利用方法を検査する。"""
from copy import deepcopy
import unittest

from gen import industry, labs


class LabTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        companies = industry.directory()["companies"]
        guides = [{"slug": name} for name in ("outgas-data", "satellite-parts-comparison")]
        cls.pages = labs.prepare(companies, guides)
        cls.thermal = cls.pages["thermal-vacuum"]["by_id"]
        cls.vibration = cls.pages["vibration"]["by_id"]

    def test_index_and_sources(self):
        for page in self.pages.values():
            structured = labs.schema(page)[0]
            self.assertEqual(structured["mainEntity"]["numberOfItems"], page["count"])
            self.assertEqual(page["rated"], sum(bool(row.get("rates")) for row in page["rows"]))
            for row, item in zip(page["rows"], structured["mainEntity"]["itemListElement"]):
                self.assertTrue(item["url"].endswith("/" + page["path"] + "#lab-" + row["id"]))
                self.assertTrue(all(r["url"] in structured["citation"] for r in row["refs"]))
                self.assertIn(row["pref"], page["places"])

    def test_chamber_geometry_does_not_count_as_working_volume(self):
        for code in ("1m", "6m", "13m", "ssc", "aes-b"):
            self.assertNotIn("sizes", self.thermal[code]["specs"])
        self.assertEqual(len(self.thermal["nec"]["size_text"]), 6)
        self.assertEqual(self.thermal["astrex"]["specs"]["sizes"], [[250, 320, 250]])

    def test_distinct_direction_and_mount_bounds(self):
        table = self.vibration["miyagi"]["specs"]["mounts"]
        self.assertEqual([(r["axis"], r["hz"][1], r.get("exclusive", False)) for r in table],
                         [(0, 2000, False), (0, 500, True), (1, 1700, True)])
        # 最大搭載質量と最高周波数を別々の台から取り出すと誤る。
        mounts = self.vibration["18t"]["specs"]["mounts"]
        self.assertTrue(any(m["kg"] == 2000 for m in mounts))
        self.assertTrue(any(m["hz"][1] == 2000 for m in mounts))
        self.assertFalse(any(m["kg"] == 2000 and m["hz"][1] == 2000 for m in mounts))
        self.assertTrue(all(m["wave"] == 0 for m in self.vibration["ishikawa"]["specs"]["mounts"]))
        self.assertIsNone(self.vibration["tentai-j"]["specs"]["mounts"][-1]["axis"])

    def test_which_prices_are_published(self):
        for page in self.pages.values():
            self.assertGreaterEqual(page["cost_count"], page["rated"])
            for row in page["rows"]:
                if "rates" in row:
                    self.assertTrue(row["quoted"], row["name"])
        self.assertFalse(self.vibration["kishu"]["quoted"])
        self.assertTrue(self.vibration["kumamoto"]["quoted"])
        self.assertNotIn("rates", self.vibration["kumamoto"])
        self.assertEqual(self.vibration["nara"]["specs"]["kg"], [300, None])
        self.assertEqual(self.thermal["kyutech-pett"]["specs"]["pressure"], [1e-5, "Torr"])
        self.assertNotIn("pressure", self.thermal["13m"]["specs"])

    def test_hours_and_tiers(self):
        for page in self.pages.values():
            for row in page["rows"]:
                specs = row["specs"]
                if "rates" not in specs:
                    continue
                if len(row["types"]) > 1:
                    self.assertEqual(len(specs["rate_modes"]), len(specs["rates"]))
                if specs.get("step"):
                    self.assertTrue(all(r[1] == "時間" for r in specs["rates"]))
        self.assertEqual(self.vibration["hits"]["specs"]["after"], {"hours": 4, "rates": [390, 520]})
        self.assertEqual(self.vibration["tentai-f"]["specs"]["after"]["hours"], 24)

    def test_malformed_data_rejected(self):
        for thermal, code, changes in [
            (True, "nec", {"sizes": [[600, 200]]}),
            (True, "nec", {"sizes": [[0, 50, 50]]}),
            (True, "nagoya", {"kg": 100}),
            (True, "nec", {"pressure": [1.0, "kPa"]}),
            (True, "nec", {"pressure": [0, "Pa"]}),
            (True, "nec", {"temperature": [150, -20, "装置"]}),
            (True, "nec", {"temperature": [-274, 70, "装置"]}),
            (True, "nec", {"load": [30, ""]}),
            (False, "miyagi", {"sizes": []}),
            (False, "tiri", {"rate_modes": ["受託"]}),
            (False, "hits", {"after": {"hours": 4, "rates": [390]}}),
            (False, "hits", {"after": {"hours": -1, "rates": [390, 520]}}),
            (False, "hits", {"step": True}),
            (False, "miyagi", {"mounts": [{"name": "水平", "axis": 2, "hz": [1, 2000]}]}),
            (False, "tiri", {"refs": []}),
            (False, "tiri", {"contact": "javascript:void(0)"}),
            (False, "tiri", {"hz": [30, 25]}),
            (False, "tiri", {"kg": [None, None]}),
        ]:
            row = deepcopy((self.thermal if thermal else self.vibration)[code])
            row.update(changes)
            with self.subTest(code=code, changes=changes), self.assertRaises(ValueError):
                labs.check(row, thermal)


if __name__ == "__main__":
    unittest.main()
