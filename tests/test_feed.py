from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from gen import config, feed


class FeedTest(unittest.TestCase):
    def test_feed_is_stable_and_published_only(self):
        guides = [{"publish":"2027-01-01","slug":"demo","h1":"A & B","description":"費用 < 100円"},
                  {"publish":"2027-01-02","slug":"next","h1":"続編","description":"2日目"},
                  {"slug":"no-date"}]
        releases = [{"id":"jan1","date":"2026-12-30","org":"研究所","field":"地上","title":"実験","fact":"発表"}]
        now = datetime(2027,1,1,0,0,tzinfo=config.JST)
        with TemporaryDirectory() as tmp,patch.object(config,"DIST_DIR",Path(tmp)):
            outfile=Path(tmp,"industry","feed.xml")
            feed.write(guides,releases,now)
            first = outfile.read_bytes()
            feed.write(guides,releases,now+timedelta(hours=2))
            self.assertEqual(first,outfile.read_bytes())
            items=ET.fromstring(first).findall("channel/item")
            self.assertEqual([x.findtext("title") for x in items],["A & B","実験"])
            self.assertEqual(items[0].findtext("description"),"費用 < 100円")
            self.assertEqual(parsedate_to_datetime(items[0].findtext("pubDate")),now)
            self.assertTrue(items[1].findtext("guid").endswith("/industry/updates/#jan1"))
            self.assertTrue(all(x.findtext("link")==x.findtext("guid") for x in items))
            with self.assertRaises(ValueError):
                feed.write(guides,releases*2,now)
