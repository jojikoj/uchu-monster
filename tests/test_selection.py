"""製品の差し替え時に選定条件と公開する根拠が食い違わないようにする。"""
from copy import deepcopy
import unittest
from unittest.mock import patch

from gen import awards, industry, selection


class SelectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = industry.directory()["companies"]
        cls.catalog = industry.catalog(rows)
        cls.deals = awards.load(rows)
        cls.guide_refs = [{"slug": f["guide"]} for f in industry.read("product_selection")["fields"].values()]

    def prepare(self, catalog=None):
        return selection.prepare(catalog or self.catalog, self.guide_refs, self.deals)

    def test_catalog_index_and_visible_order(self):
        fields = self.prepare()
        expected = {p["id"] for p in self.catalog["rows"]}
        actual = []
        for key, page in fields.items():
            ids = [p["id"] for c in page["chapters"] for p in c["entries"]]
            actual += ids
            self.assertEqual(page["count"], len(ids))
            data = selection.schema(page)[0]["mainEntity"]
            self.assertEqual(data["numberOfItems"], len(ids))
            for i, item in enumerate(data["itemListElement"]):
                self.assertTrue(item["url"].endswith("/products/" + key + "/#model-" + ids[i]))
                self.assertEqual(item["position"], i + 1)
        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(set(actual), expected)

    def test_changed_specs_must_be_reconciled(self):
        catalog = deepcopy(self.catalog)
        row = next(p for p in catalog["rows"] if p["id"] == "pbr-30")
        row["specs"]["電力"] = "値を変更"
        with self.assertRaisesRegex(ValueError, "仕様変更"):
            self.prepare(catalog)

    def test_duplicate_product(self):
        values = industry.read("product_selection")
        ids = values["fields"]["body"]["chapters"][0]["ids"]
        ids.append(ids[0])
        with patch.object(selection.industry, "read", return_value=values):
            with self.assertRaisesRegex(ValueError, "型番"):
                self.prepare()

    def test_inverted_limits(self):
        values = industry.read("product_selection")
        values["fields"]["electronic"]["rules"][0]["limits"][0] = [100, 41]
        with patch.object(selection.industry, "read", return_value=values):
            with self.assertRaisesRegex(ValueError, "上下限"):
                self.prepare()

    def test_initial_values(self):
        for page in self.prepare().values():
            defaults = [x["value"] for x in page["inputs"]]
            expected = {
                "power": [True, False], "electronic": [True, False], "body": [True, True, False],
                "motion": [True, True], "optics": [False, False], "radio": [True, False],
                "instrument": [False, True],
            }
            if page["key"] not in expected:
                continue
            actual = []
            for row in page["rules"]:
                fits = []
                for value, (low, high, *_) in zip(defaults, row["limits"]):
                    fits.append((low is None or low <= value) and (high is None or value <= high))
                actual.append(all(fits))
            self.assertEqual(actual, expected[page["key"]])

    def test_comparison_points(self):
        fields = self.prepare()
        for key, expected in [("wheel", ["arw-0-35", "mpc-micro"]),
                              ("drive", ["asp-28d3", "asp-42d1", "asp-42d2"])]:
            f = fields[key]
            fits = [r["id"] for r in f["rules"] if all(
                (lo is None or lo <= x["value"]) and (hi is None or x["value"] <= hi)
                for (lo, hi), x in zip(r["limits"], f["inputs"]))]
            self.assertEqual(fits, expected)
            self.assertEqual(set(f["evidence"]), {r["id"] for r in f["rules"]})

    def test_one_configuration_per_row(self):
        # TYPE Sの質量は5N·m·s時の公表値。別仕様の10N·m·sを代入しない。
        data = industry.read("product_selection")
        r = next(x for x in data["fields"]["wheel"]["rules"] if x["id"] == "mpc-s")
        r["limits"][0][1] = 10
        with patch.object(selection.industry, "read", return_value=data):
            with self.assertRaisesRegex(ValueError, "条件の数値"):
                self.prepare()

    def test_mounting_thickness_source(self):
        catalog = deepcopy(self.catalog)
        adapter = next(p for p in catalog["rows"] if p["id"] == "ha81-01")
        adapter["url"], adapter["reference"] = adapter["reference"], adapter["url"]
        with self.assertRaisesRegex(ValueError, "参照先"):
            self.prepare(catalog)

    def test_extreme_temperatures(self):
        data = industry.read("product_selection")
        f = data["fields"]["electronic"]
        f["inputs"][2]["value"] = -55
        with patch.object(selection.industry, "read", return_value=data):
            with self.assertRaisesRegex(ValueError, "最低温度"):
                self.prepare()


if __name__ == "__main__":
    unittest.main()
