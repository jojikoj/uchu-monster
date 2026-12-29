"""Run with python -m unittest discover -s tests. フィード取得・外部通信は不要。"""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from gen import bids, build, config
from gen.collect_procurement import changes, extract_deadline, wareki_to_iso
from gen.launch_data import unique_launches


def jst(when):
    return datetime.fromisoformat(when).replace(tzinfo=config.JST)


class AnnouncementTest(unittest.TestCase):
    def test_japan_calendar(self):
        for text, value in (
            ("令和 ９ 年２月２８日", "2027-02-28"),
            ("令和９年２月２９日", None),
            ("令和元年4月30日", None),
            ("平成31年5月1日", None),
            ("平成31年4月30日", "2019-04-30"),
            ("2028年02月29日", "2028-02-29"),
        ):
            self.assertEqual(wareki_to_iso(text), value)

    def test_clock(self):
        for stamp, value in (("正午", "12:00"), ("午後３時３０分", "15:30"),
                             ("１６：０５", "16:05"), ("午後12時", "12:00"), ("", None)):
            self.assertEqual(extract_deadline("提出期限：令和 9 年 1 月 8 日（金） " + stamp),
                             ("2027-01-08", value))

    def test_inconsistent_time_withheld(self):
        for suffix in ("（月）15時", "（金）15時半", "正午15時", "24時", "13時70分",
                       "3時 UTC", "午前13時", "12:00〜14:00", "15時\n期限：2027年1月9日"):
            self.assertEqual(extract_deadline("期限：2027年1月8日" + suffix), (None, None), suffix)

    def test_question_period_ignored(self):
        self.assertEqual(extract_deadline("質問 期限：2027年1月8日 12時\n提出期限：2027年1月10日 13時"),
                         ("2027-01-10", "13:00"))

    def test_amendments_in_one_cell(self):
        html = ('<a href="original.pdf">公告</a><a href="updated.pdf"><b>訂 正</b></a>'
                '<a href="https://example.org/x.pdf">訂正</a><a href="end.pdf">取り消し</a>')
        urls = changes(html, "koukoku.html")
        self.assertEqual(urls, {"correction": config.JAXA_COMPE + "updated.pdf",
                                "cancellation": config.JAXA_COMPE + "end.pdf"})

    def test_display_end_is_not_a_deadline(self):
        self.assertEqual(bids.portal_fields("掲載期間：2028年1月1日～2028年2月末")[1], "2028-02-29")
        self.assertEqual(bids.instant("2027-01-08", None), jst("2027-01-09T00:00"))


class BidsTest(unittest.TestCase):
    def setUp(self):
        self.item = dict(name="試験装置（RE-123）", org="JAXA", issued="2027-01-01", url="https://example.org/bid.pdf",
                         deadline="2027-01-12", deadline_time="17:00")
        self.note = dict(source_url=self.item["url"], advance="2027-01-08", advance_label="申込",
                         required=True, submission="2027-01-12 16:00")

    def get(self, when, more=None):
        edits = {"checked": "2027-01-02", "records": {"a": self.note}, "unavailable": {}}
        with patch("gen.bids.industry.read", return_value=edits):
            rows = bids.prepare({"a": self.item, **(more or {})}, jst(when), lambda _: "装置")["rows"]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_three_distinct_steps(self):
        r = self.get("2027-01-08T23:59")
        self.assertEqual((r["state"], r["next_date"], r["next_time"]), ("open", "2027-01-08", ""))
        r = self.get("2027-01-09T00:00")
        self.assertEqual((r["state"], r["next_label"], r["next_time"]), ("follow", "提案書の送付", "16:00"))
        self.assertEqual(self.get("2027-01-12T16:00")["state"], "closed")

    def test_optional_step(self):
        self.note["required"] = False
        self.assertEqual(self.get("2027-01-09T00:00")["state"], "open")

    def test_cancellation(self):
        self.assertEqual(self.get("2027-01-02", {"b": {"name": "公告取消（RE-123）"}})["state"], "closed")
        self.item["cancellation"] = "https://example.org/cancel.pdf"
        self.assertEqual(self.get("2027-01-02")["state"], "closed")

    def test_correction_uses_matching_documents_only(self):
        self.item["correction"] = "https://example.org/update.pdf"
        self.assertEqual(self.get("2027-01-02")["state"], "check")
        self.note.update(correction=self.item["correction"], deadline_time="17:10")
        self.assertEqual(self.get("2027-01-02")["deadline_time"], "17:10")
        self.item["url"] = "https://example.org/new.pdf"
        self.assertIsNone(self.get("2027-01-02")["deadline"])

    def test_past_or_invalid_deadline(self):
        self.note = None
        for v in ("2026-01-01", "2027-02-29"):
            self.item["deadline"] = v
            self.assertTrue(self.get("2027-01-02")["caution"])

    def test_ical_utf8(self):
        text = "DESCRIPTION:" + "共同研究・観測🚀" * 10
        value = bids.fold_line(text)
        self.assertEqual(value.replace("\r\n ", ""), text)
        self.assertTrue(all(len(line.encode()) <= 75 for line in value.split("\r\n")))


class LaunchTest(unittest.TestCase):
    def test_result_precedes_upcoming(self):
        row = dict(id="a", upcoming=True, last_updated="2027-01-02T20:00:00Z")
        done = dict(id="a", upcoming=True, status="Success", last_updated="2027-01-01T20:00:00Z")
        for rows in ([row, done], [done, row]):
            self.assertEqual(unique_launches(rows), [dict(done, upcoming=False)])

    def test_newer_schedule_wins(self):
        rows = [dict(id="x", last_updated=x, upcoming=True) for x in ("2027-01-02", "2027-01-01")]
        self.assertEqual(unique_launches(rows), [rows[0]])

    def test_date_precision(self):
        dt = datetime(2027, 12, 31, 23, tzinfo=timezone.utc)
        self.assertEqual(build.fuzzy_label(dt, "Year"), "2027年内（日付未定）")
        self.assertIn("10〜12月", build.fuzzy_label(dt, "Quarter 4"))
        self.assertIsNone(build.fuzzy_label(dt, "Minute"))
        self.assertEqual(build.fuzzy_label(dt, "Unknown"), "日付未定")

    def test_deadline_does_not_mark_launch_as_past(self):
        day = jst("2027-01-01T00:00")
        item = dict(slug="test", window_start="2026-12-31T17:00:00Z", window_end="2026-12-31T18:00:00Z",
                    viewing={"deadline": {"end": day.isoformat()}})
        first = build.prepare_japan_page(item, [], {}, day - timedelta(seconds=1))
        self.assertEqual(first["days_left"], 1)
        self.assertFalse(first["visit_due"]["passed"])
        at = build.prepare_japan_page(item, [], {}, day)
        self.assertEqual(at["days_left"], 0)
        self.assertTrue(at["visit_due"]["passed"])
        self.assertFalse(at["past"])
        self.assertTrue(build.prepare_japan_page(item, [], {}, day + timedelta(hours=4))["changed"])


if __name__ == "__main__":
    unittest.main()
