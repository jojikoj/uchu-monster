"""外部サイトに照会せず、公開データの取得失敗と復旧を再現する。"""
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from gen import collect_procurement as collector
from gen import config, tender_sources


NOW = datetime(2026, 12, 30, 3, 0, tzinfo=config.JST)
BEFORE = (NOW - timedelta(hours=2)).astimezone(timezone.utc).isoformat()


def response(mime, data=b""):
    obj = MagicMock()
    obj.__enter__.return_value = obj
    obj.headers = {"Content-Type": mime}
    obj.iter_content.return_value = [data]
    return obj


def document(hits=0, rows=""):
    return (f"<Results><Version>1</Version><SearchResults><SearchHits>{hits}</SearchHits>"
            f"{rows}</SearchResults></Results>").encode()


class FeedTest(unittest.TestCase):
    def test_abort_before_reading_unexpected_response(self):
        wrong = response("application/octet-stream")
        with patch.object(collector.requests, "get", return_value=wrong) as remote:
            rows, errors = collector.fetch_kkj("2026-04-01")
        self.assertFalse(rows)
        self.assertTrue(errors)
        self.assertEqual(remote.call_count, 1)
        self.assertTrue(remote.call_args.kwargs["stream"])
        wrong.iter_content.assert_not_called()
        self.assertEqual(wrong.__exit__.call_count, 1)

    def test_200_empty_or_invalid_xml(self):
        for data in (b"", b"<html></html>", document(1), b"<Results/>", b"<Results>"):
            with patch.object(collector.requests, "get", return_value=response("text/xml", data)):
                rows, errors = collector.fetch_kkj("2026-04-01")
                self.assertFalse(rows)
                self.assertTrue(errors)

    def test_real_zero_and_row(self):
        row = ("<SearchResult><Key>one</Key><ProjectName>人工衛星の地上試験</ProjectName>"
               "<OrganizationName>試験大学</OrganizationName><CftIssueDate>2026-12-29</CftIssueDate>"
               "<ExternalDocumentURI>https://example.org/a</ExternalDocumentURI></SearchResult>")
        with patch.object(collector, "KKJ_QUERIES", ["宇宙", "人工衛星"]), patch.object(collector.time, "sleep"), \
             patch.object(collector.requests, "get", side_effect=[
                 response("application/xml; charset=utf-8", document()),
                 response("text/xml", document(1, row))]):
            rows, errors = collector.fetch_kkj("2026-04-01")
            self.assertFalse(errors)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["kkj_key"], "one")

    def test_migration_keeps_last_observation(self):
        items = {k: dict(source=k, last_seen=BEFORE) for k in ("kkj", "jaxa")}
        status = {"procurement": {"ok": False, "jaxa": 1, "kkj": 0, "checked_at": NOW.isoformat(),
                                  "errors": ["kkj[test]: format"]}}
        view = tender_sources.summarize(status, items, NOW)
        self.assertFalse(view["xml_ok"])
        self.assertEqual([r["key"] for r in view["stale"]], ["kkj"])
        self.assertEqual(view["stale"][0]["label"], "2026/12/30 01:00")
        older = tender_sources.summarize(status, items, NOW + timedelta(days=2))
        self.assertEqual(len(older["stale"]), 2)

    def test_keep_cached_records_and_recover(self):
        j = {"source": "jaxa", "name": "公募", "contract_no": "RE-1"}
        cached = dict(source="kkj", name="試験", last_seen=BEFORE, deadline="2027-01-15")
        failed = response("text/html")
        with TemporaryDirectory() as tmp, patch.object(config, "DATA_DIR", Path(tmp)), \
             patch.object(collector, "fetch_jaxa", return_value=([j], [])), \
             patch.object(collector, "KKJ_QUERIES", ["試験"]), patch.object(collector.time, "sleep"), \
             patch.object(collector, "_now", return_value=NOW.isoformat()), \
             patch.object(collector.requests, "get", side_effect=[failed, response("application/xml", document())]), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            collector._save("procurement.json", {"items": {"old": cached}})
            for fresh in [False, True]:
                self.assertEqual(collector.main(), 0)
                items = json.loads(Path(tmp, "procurement.json").read_text())["items"]
                self.assertEqual(items["old"], cached)
                self.assertEqual(len(items), 2)
                status = json.loads(Path(tmp, "status.json").read_text())
                view = tender_sources.summarize(status, items, NOW)
                self.assertEqual(view["xml_ok"], fresh)
                self.assertEqual(bool(view["stale"]), not fresh)
                self.assertEqual(status["procurement"]["sources"]["kkj"]["last_success"],
                                 NOW.isoformat() if fresh else BEFORE)
                self.assertEqual(status["procurement"]["sources"]["jaxa"]["last_success"], NOW.isoformat())
