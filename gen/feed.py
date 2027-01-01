"""編集部の発表要約と公開日のある解説。同じ資料を再ビルドするたびに新着扱いしない。"""
from datetime import date, datetime
from email.utils import format_datetime
from xml.etree import ElementTree as ET

from . import config


def write(guides, updates, now):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    url = config.SITE_BASE_URL + "/industry/"
    title = "UCHU 宇宙産業の動きと実務ガイド"
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = url + "updates/"
    ET.SubElement(channel, "description").text = (
        "宇宙企業と公的機関の発表、宇宙の仕事を調べるための解説。日付は原資料の公表日またはガイドの公開日です。")
    ET.SubElement(channel, "language").text = "ja"
    ns = "http://www.w3.org/2005/Atom"
    ET.register_namespace("atom", ns)
    ET.SubElement(channel, "{" + ns + "}link", href=url + "feed.xml", rel="self", type="application/rss+xml")
    rows = [(g["publish"], "実務ガイド", g["h1"], g["description"],
             config.SITE_BASE_URL + "/guide/" + g["slug"] + "/") for g in guides if g.get("publish")]
    rows.extend((x["date"], x["field"], x["title"], x["org"] + "の発表　" + x["fact"],
                 url + "updates/#" + x["id"]) for x in updates)
    seen = set()
    for day, category, headline, body, link in sorted(rows, key=lambda r: r[0], reverse=True):
        if date.fromisoformat(day) > now.astimezone(config.JST).date():
            continue
        if link in seen:
            raise ValueError("RSSで同じ資料に複数の見出し " + link)
        seen.add(link)
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = headline
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="true").text = link
        ET.SubElement(item, "description").text = body
        ET.SubElement(item, "category").text = category
        ET.SubElement(item, "pubDate").text = format_datetime(datetime.fromisoformat(day).replace(tzinfo=config.JST))
        if len(seen) == 60:
            break
    ET.indent(root)
    dest = config.DIST_DIR / "industry" / "feed.xml"
    dest.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(dest, encoding="utf-8", xml_declaration=True)
