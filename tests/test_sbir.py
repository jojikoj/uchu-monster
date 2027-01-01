"""公表日・審査・金額と企業別の累計を検算。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gen import config, industry, sbir


class SbirTest(unittest.TestCase):
    def setUp(self):
        self.doc = industry.read("sbir")
        self.rows = {r["id"]: r for r in sbir.ledger(self.doc)}

    def test_separate_stages(self):
        expected = {
            "interstellar": (2000, 6070, 11300),
            "space-one": (320, 1640, 4460),
            "innovative-space-carrier": (2000, 6085, None),
            "space-walker": (2000, None, None),
            "astroscale": (2690, 6560, None),
            "pale-blue": (1580, 1960, None),
            "bull": (1470, 1570, None),
        }
        rows = sbir.ledger(dict(self.doc, gates=[g for g in self.doc["gates"] if g["date"] <= "2026-10-07"]))
        self.assertEqual({r["id"]: tuple(r["values"]) for r in rows}, expected)
        for r in rows:
            self.assertEqual(r["total"], sum(n or 0 for n in expected[r["id"]]))

    def test_revision_is_not_an_addition(self):
        initial, limit, update, review = self.rows["pale-blue"]["history"][:4]
        self.assertEqual([e["total"] for e in (initial, limit, update, review)], [1580, 2750, 3540, 3540])
        self.assertEqual((update["old"], update["million"], update["delta"]), (1170, 1960, 790))
        self.assertIsNone(review["delta"])
        self.assertEqual(sbir.oku(None), "—")
        self.assertEqual(sbir.oku(85), "0.85")
        self.assertEqual(sbir.oku(0), "0")

    def test_extra_award_twice_on_extension(self):
        events = self.rows["innovative-space-carrier"]["history"]
        self.assertEqual([e["total"] for e in events[:5]], [2000, 7000, 7085, 7085, 8085])
        self.assertEqual([e["phase"] for e in events[:5]], [1, 2, 2, 2, 2])

    def test_out_of_sequence_is_rejected(self):
        gates = self.doc["gates"]
        with self.assertRaises(ValueError):
            sbir.ledger(dict(self.doc, gates=[gates[0], *gates]))
        gate = gates[1]
        for change in (dict(phase=3), dict(kind="追加"), dict(kind="改定"), dict(kind="審査"),
                       dict(million=0), dict(million=1.5), dict(id="unknown")):
            with self.subTest(**change), self.assertRaises(ValueError):
                sbir.ledger(dict(self.doc, gates=[gates[0], dict(gate, events=[dict(gate["events"][0], **change)])]))

    def test_exports(self):
        firms = {c["id"]: c for c in industry.directory()["companies"]}
        articles = {k: {"img": v} for k, v in industry.read("guide_images")["guides"].items()}
        page = sbir.prepare(firms, articles)
        with TemporaryDirectory() as tmp, patch.object(config, "DIST_DIR", Path(tmp)):
            sbir.write(page)
            with (Path(tmp) / page["file"]).open(encoding="utf-8-sig", newline="") as f:
                header, *rows = csv.reader(f)
        self.assertEqual(header, sbir.HEADERS)
        self.assertEqual(len(rows), sum(len(g["events"]) for g in self.doc["gates"]))
        self.assertTrue(all(len(r) == len(header) for r in rows))
        self.assertEqual([r[0] for r in rows], sorted(r[0] for r in rows))
        self.assertEqual(next(r[5:10] for r in rows if r[2] == "Pale Blue" and r[0] == "2026-06-30"),
                         ["1960", "1170", "790", "1960", "3540"])
