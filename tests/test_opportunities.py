"""公開ニーズ、登録期限、商談会日程の境界と出典を照合する。"""
import csv
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gen import build, config, industry, opportunities


def make(iso):
    now = datetime.fromisoformat(iso).replace(tzinfo=config.JST)
    return now, opportunities.prepare(now)


class Opportunities(unittest.TestCase):
    def setUp(self):
        self.now, self.data = make("2026-12-30T12:00")
        self.needs = self.data["needs"]

    def test_company_links(self):
        companies = industry.directory()["companies"]
        opportunities.attach_companies(self.data, companies)
        buyers = {x["id"]: x for x in companies if "needs" in x}
        self.assertEqual(len(buyers), 11)
        links = [x["anchor"] for x in self.needs["rows"] if "anchor" in x]
        self.assertCountEqual(links, buyers.keys())
        self.assertEqual(buyers["arkedge"]["needs"]["count"], 24)
        self.assertTrue(buyers["arkedge"]["needs"]["organizer"])
        self.assertFalse(buyers["letara"]["needs"]["organizer"])
        self.needs["directory"]["Letara"] = "missing"
        with self.assertRaises(ValueError):
            opportunities.attach_companies(self.data, companies)

    def test_coverage(self):
        expected = set()
        for i, n in enumerate([2, 12, 5, 22, 19], 1):
            expected.update(f"h{i}-{k}" for k in range(1, n + 1))
        for i, n in enumerate([6, 1, 1, 1, 2, 3, 4, 5, 2], 1):
            expected.update(f"n{i}-{chr(97+k)}" for k in range(n))
        self.assertEqual(set(self.needs["by_id"]), expected)
        self.assertEqual([s["count"] for s in self.needs["sources"].values()], [60, 25])
        self.assertEqual(len(self.needs["buyers"]), 13)
        self.assertEqual(self.needs["fields"]["航空"], 9)
        self.assertEqual(self.needs["fields"]["宇宙"], 14)
        for x in self.needs["rows"]:
            self.assertIn(x["pdf"].split("#")[0], opportunities.schema(self.needs)[0]["citation"])
            self.assertIn(x["page"], range(1, 6) if x["source"] == "hokkaido" else (2,))
            self.assertEqual(len(x["tags"]), len(set(x["tags"])))
        self.assertEqual(self.needs["by_id"]["n5-b"]["number"], "⑤-B")
        self.assertIn("浜島精機", self.needs["by_id"]["n5-b"]["fact"])

    def test_distinguish_requirements(self):
        rows = self.needs["by_id"]
        self.assertEqual({i for i, x in rows.items() if "r" in x["flags"]}, {"h2-9", "h2-10"} | {f"n1-{i}" for i in "abcdef"})
        self.assertEqual({i for i, x in rows.items() if "a" in x["flags"]}, {"h2-3", "n5-b"} | {f"n1-{i}" for i in "abcdef"})
        self.assertIn("q", rows["n5-b"]["flags"])
        self.assertNotIn("q", rows["h2-3"]["flags"])
        self.assertIn("p", rows["n7-d"]["flags"])
        self.assertNotIn("r", rows["h5-8"]["flags"])
        for x in self.needs["cases"]:
            self.assertEqual(len({j["id"] for j in x["items"]}), 2)

    def test_technical_conditions(self):
        focus, all_fields = self.needs["cross"]
        self.assertEqual([focus["total"],all_fields["total"]],[54,85])
        self.assertEqual(focus["overlap"],[])
        self.assertEqual(set(all_fields["overlap"]),{f"n1-{k}" for k in "abcdef"})
        self.assertEqual([c["n"] for c in focus["rows"][0]["cells"]],[54,9,2,1,12,16,7])
        links=set()
        for table in [focus,all_fields]:
            for row in table["rows"]:
                group=[r for r in self.needs["rows"]
                       if (table["key"]=="all" or r["field"] not in ("航空","成層圏気球"))
                       and (row["tag"]=="any" or row["tag"] in r["tags"])]
                self.assertEqual(row["buyers"],len({x["buyer"] for x in group}))
                for c in row["cells"]:
                    self.assertEqual(c["n"],sum(c["code"] in x["flags"] or c["code"]=="total" for x in group))
                    self.assertEqual(bool(c["anchor"]),bool(c["n"]))
                    if c["anchor"]:
                        self.assertNotIn(c["anchor"],links)
                        links.add(c["anchor"])
        self.assertEqual(len(links),162)

    def test_local_time(self):
        def statuses(when, name):
            e = make(when)[1]["matching"]["by_id"][name]
            return {t["id"]: t["state"] for t in e["times"]}
        self.assertEqual(statuses("2027-01-18T16:59:59", "hokkaido")["apply"], "upcoming")
        self.assertEqual(statuses("2027-01-18T17:00:00", "hokkaido")["apply"], "past")
        self.assertEqual(statuses("2027-01-21T13:30", "hokkaido")["meet"], "current")
        self.assertEqual(statuses("2027-01-21T16:30", "hokkaido")["meet"], "past")
        nagano = statuses("2027-01-22T21:00", "nagano")
        self.assertEqual(nagano["sheet"], "current")
        self.assertEqual(nagano["apply"], "past")
        self.assertEqual(nagano["seminar"], "upcoming")
        self.assertEqual(statuses("2027-01-23T00:00", "nagano")["sheet"], "past")
        self.assertEqual(statuses("2027-01-29T18:00", "chubu")["apply"], "current")
        self.assertEqual(statuses("2027-01-30T00:00", "chubu")["apply"], "past")
        self.assertEqual(statuses("2027-01-22T04:00", "jgoodtech")["apply"], "current")

    def test_outputs(self):
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            opportunities.export(self.data, self.now, build.Site._ics_esc)
            ics = list(Path(tmp, "calendar").glob("*.ics"))
            self.assertEqual(len(ics), 12)
            uids = set()
            for p in ics:
                text = p.read_bytes()
                self.assertTrue(text.endswith(b"END:VCALENDAR\r\n"))
                self.assertTrue(all(len(line) <= 75 for line in text.split(b"\r\n")))
                lines = text.decode().replace("\r\n ", "").splitlines()
                uids.update(s for s in lines if s.startswith("UID:"))
                self.assertEqual(sum(s.startswith("DTSTART") for s in lines), 1)
            self.assertEqual(len(uids), 12)
            def one(name):
                return Path(tmp, "calendar", "match-" + name + ".ics").read_text()
            self.assertIn("DTSTART:20270122T080000Z", one("nagano-apply"))
            self.assertIn("DTSTART;VALUE=DATE:20270122", one("nagano-sheet"))
            self.assertIn("DTEND:20270210T080000Z", one("nagano-meet"))
            self.assertIn("DTSTART;VALUE=DATE:20270222", one("chubu-entry"))
            with Path(tmp, opportunities.CSV_FILE).open(encoding="utf-8-sig") as f:
                rows = list(csv.reader(f))
            self.assertEqual(len(rows), 86)
            self.assertTrue(all(len(r) == 10 for r in rows))
            self.assertEqual(len(set(r[0] for r in rows)), 86)
            self.assertTrue(all(r[6].endswith("#page=2") for r in rows[-25:]))
            with Path(tmp, opportunities.CONDITION_FILE).open(encoding="utf-8-sig") as f:
                counts=list(csv.reader(f))
            self.assertEqual(len(counts),33)
            self.assertTrue(all(len(row)==len(counts[0]) for row in counts))
            self.assertEqual(counts[1][2:4],["22", "9"])
            self.assertTrue(all(row[-1].startswith(config.SITE_BASE_URL+"/nyusatsu/needs/#") for row in counts[1:]))

    def test_long_after(self):
        now, data = make("2027-02-23T00:00")
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            opportunities.export(data, now, build.Site._ics_esc)
            self.assertEqual(len(list(Path(tmp, "calendar").glob("*.ics"))), 0)
            self.assertEqual(len(data["needs"]["rows"]), 85)
            self.assertTrue(all(t["state"] == "past" for e in data["matching"]["events"] for t in e["times"]))


if __name__ == "__main__":
    unittest.main()
