"""打ち上げ日、リンクと時刻の誤表示を防ぐ。すべて日本時間。"""
import unittest

from gen import flight_board as flight
from gen.build import prepare_launch


def item(**attrs):
    sample = dict(id="xyz-123", upcoming=True, status="Go", name="Test | Event A",
                  net="2026-12-31T15:15:45Z", net_precision="Second",
                  window_start="2026-12-31T14:40:00Z", window_end="2026-12-31T15:40:00Z")
    sample.update(attrs)
    return prepare_launch(sample, NOW)


NOW = flight.moment("2026-12-31T15:00:00Z")


class FlightBoardTests(unittest.TestCase):
    def test_exact(self):
        a = item()
        flight.add_context(a, {}, NOW)
        self.assertEqual(a["day"], "2027-01-01")
        self.assertEqual(a["display_time"], "0:15:45")
        self.assertEqual(a["window_text"], "12/31 23:40〜1/1 0:40")
        self.assertTrue(a["single_ics"].endswith("world-xyz-123.ics"))
        self.assertIn("0:15:45", a["when"])

    def test_clock(self):
        self.assertIsNone(flight.moment("2027-01-01T12:34:56"))
        self.assertIsNone(flight.moment(None))
        self.assertIsNone(flight.moment("2027-01-01T25:34:56Z"))
        a = item(window_end="2026-12-31T15:01:01Z")
        flight.add_context(a, {}, NOW)
        self.assertNotIn("window_text", a)
        self.assertNotIn("until", a)

    def test_day_boundary(self):
        first, last = item(), item(net="2027-01-07T14:59:59Z")
        next_day = item(net="2027-01-07T15:00:00Z")
        unknown = item(net_precision="Quarter 1")
        final = item(upcoming=False, status="Success")
        s = flight.prepare([first, last, next_day], [unknown], [final], {}, NOW)
        self.assertEqual(len(s["days"]), 7)
        self.assertEqual(s["days"][0], dict(date="2027-01-01", label="1/1（金）", count=2))
        self.assertEqual(s["plans"], [first])
        self.assertEqual(s["done"], [final])
        self.assertEqual(s["week"], [first, last])
        self.assertNotIn("day", unknown)
        self.assertNotIn("single_ics", final)
        self.assertNotIn("single_ics", unknown)

    def test_unprecise_or_changed(self):
        for attrs in (dict(net_precision="Hour"), dict(net_precision="Day"),
                      dict(status="TBD", net="2027-01-01T00:00:00Z"), dict(status="Hold"),
                      dict(status="In Flight"), dict(id="../../file"), dict(change_warning=True)):
            a = item(**attrs)
            flight.add_context(a, {}, NOW)
            self.assertNotIn("single_ics", a)
        self.assertEqual(item(net_precision="Hour")["when"], "2027年1月1日（金） 0時台")

    def test_mark_awaiting_after_window(self):
        a = item()
        flight.add_context(a, {}, flight.moment("2026-12-31T15:20:00Z"))
        self.assertNotIn("awaiting", a)
        b = item()
        flight.add_context(b, {}, flight.moment("2026-12-31T15:41:00Z"))
        self.assertTrue(b["awaiting"])
        self.assertNotIn("single_ics", b)
        self.assertEqual(b["status"], "Go")

    def test_official_first_and_unique(self):
        a = item(vid_urls=[
            dict(url="https://www.example.org/1", type="Unofficial Webcast"),
            dict(url="https://m.example.org/3", type="Re-stream"),
            dict(url="https://m.example.org/3", type="Official Webcast"),
            dict(url="https://www.example.org/2", type="Unofficial Webcast")])
        flight.add_context(a, {}, NOW)
        self.assertEqual([x["official"] for x in a["vid_urls"]], [True, False, False])
        self.assertEqual(a["official_stream"]["host"], "m.example.org")
        self.assertEqual(a["vid_urls"][1]["host"], "example.org")
        for link in ["javascript:alert(0)", "https://who@example.org", "//example.org", "http://a.com",
                     "https://a.com:1234/", "https://example.org/\n", "https://[", r"https://exploit\user@www.example.org/"]:
            self.assertIsNone(flight.external({"url": link}))

    def test_revision_count(self):
        rows = [dict(net=f"2027-01-0{i}T19:00:00Z", seen=f"2026-12-0{i}T14:05:00Z", precision="Minute")
                for i in range(1, 9)]
        archive = {"xyz-123": {"changes": rows + rows[-1:] + [dict(net=None)]}}
        entries = flight.revisions(item(), archive)
        self.assertEqual(len(entries), 6)
        self.assertEqual(entries[0]["when"], "2027/1/4 4:00")
        self.assertEqual(entries[-1]["seen"], "12/8 23:05")
        self.assertEqual(flight.revisions(dict(page="jp-launch"), archive), [])
