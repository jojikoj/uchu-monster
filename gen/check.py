"""公開前の検査。1つでも落ちたら終了コード1（GitHub Actions はここで止まり、公開しない）。

旧サイトでは、テンプレート由来の404や noindex の付け間違いを何週間も出荷していた
（memory feedback_silent_failures）。生成物の全部を毎回見る。
"""
from __future__ import annotations

import csv
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse
from xml.etree import ElementTree

from . import config


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = None; self._in_title = False; self.h1 = 0; self.desc = None; self.canon = None
        self.ids = set()
        self.repeated = set()
        self.robots = None; self.links = []; self.ld = []; self._in_ld = False; self._buf = ""
    def handle_starttag(self, tag, a):
        a = dict(a)
        if a.get("id"):
            if a["id"] in self.ids:
                self.repeated.add(a["id"])
            self.ids.add(a["id"])
        if tag == "meta" and a.get("property") == "og:image" and a.get("content"):
            self.links.append(a["content"])
        if tag == "title": self._in_title = True; self.title = ""
        elif tag == "h1": self.h1 += 1
        elif tag == "meta" and a.get("name") == "description": self.desc = a.get("content")
        elif tag == "meta" and a.get("name") in ("robots", "googlebot"): self.robots = a.get("content")
        elif tag == "link" and a.get("rel") == "canonical": self.canon = a.get("href")
        elif tag in ("a", "link", "script", "img") and (a.get("href") or a.get("src")):
            self.links.append(a.get("href") or a.get("src"))
        if tag == "script" and a.get("type") == "application/ld+json": self._in_ld = True; self._buf = ""
    def handle_endtag(self, tag):
        if tag == "title": self._in_title = False
        if tag == "script" and self._in_ld: self.ld.append(self._buf); self._in_ld = False
    def handle_data(self, d):
        if self._in_title: self.title += d
        if self._in_ld: self._buf += d


def main() -> int:
    dist = config.DIST_DIR
    base = config.SITE_BASE_URL
    errs: list[str] = []
    pages = sorted(dist.rglob("*.html"))
    titles = {}
    ids, references, expected = {}, [], set()
    origin = urlparse(base)
    downloads = set()
    for f in pages:
        rel = f.relative_to(dist).as_posix()
        if rel.endswith("index.html"):
            expected.add(base + "/" + rel[:-len("index.html")])
    for f in pages:
        rel = f.relative_to(dist).as_posix()
        text = f.read_text(encoding="utf-8")
        p = P(); p.feed(text)
        ids[rel] = p.ids
        references.extend((rel, href) for href in p.links)
        for duplicate in p.repeated:
            errs.append(f"{rel}: id 重複 {duplicate}")
        is404 = rel == "404.html"
        if not p.title or not p.title.strip(): errs.append(f"{rel}: title なし")
        if p.h1 != 1: errs.append(f"{rel}: h1 が {p.h1} 個")
        if not is404:
            if not p.desc or len(p.desc) < 50: errs.append(f"{rel}: description が無いか短い")
            exp = base + "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
            if p.canon != exp: errs.append(f"{rel}: canonical {p.canon} != {exp}")
            if p.robots and "noindex" in p.robots: errs.append(f"{rel}: noindex が付いている")
            titles.setdefault(p.title, []).append(rel)
        # 調べ役の作業メモが公開文に紛れ込むのを止める（2026-11-29 に1件見つけた）
        plain = re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", text, flags=re.S))
        for memo in ("本調査", "未読", "確認できず", "要確認", "TODO", "TBD）", "推測で"):
            if memo in plain:
                errs.append(f"{rel}: 作業メモらしい語「{memo}」")
        for bad in ("None", "{{", "}}", "nan", "undefined", "Traceback"):
            body = re.sub(r"<script.*?</script>", "", text, flags=re.S)
            if re.search(r"(?<![A-Za-z])" + re.escape(bad) + r"(?![A-Za-z])", re.sub(r"<[^>]+>", " ", body)):
                errs.append(f"{rel}: 本文に「{bad}」")
        for j in p.ld:
            try:
                ld = json.loads(j)
            except ValueError as e:
                errs.append(f"{rel}: 構造化データが壊れている {e}")
                continue
            if isinstance(ld, dict) and ld.get("@type") == "Dataset":
                references.append((rel,ld["url"]))
                files = ld.get("distribution", [])
                if isinstance(files,dict):
                    files = [files]
                for file in files:
                    if file.get("encodingFormat")=="text/csv":
                        dest = file.get("contentUrl", "")
                        downloads.add(dest)
                        references.append((rel,dest))
            if isinstance(ld, dict) and ld.get("@type") == "CollectionPage":
                listing = ld["mainEntity"]
                entries = listing["itemListElement"]
                if ld.get("url") != p.canon or listing["numberOfItems"] != len(entries):
                    errs.append(f"{rel}: 一覧の件数・URLを確認してください")
                for i, entry in enumerate(entries, 1):
                    if entry.get("position") != i or not entry.get("name") or not entry["url"].startswith(base + "/"):
                        errs.append(f"{rel}: リスト項目の番号・名前・URLを確認してください")
                    references.append((rel, entry["url"]))
    # 統計一覧、構造化データ、各表から明細へ戻るリンクの食い違いを公開前に検出。
    for file in dist.rglob("*.csv"):
        rel = file.relative_to(dist).as_posix()
        url = base + "/" + rel
        if url not in downloads or ("industry/index.html",url) not in references:
            errs.append(f"{rel}: 集計表の出典ページか産業マップからのリンクがありません")
        with file.open(encoding="utf-8-sig",newline="") as stream:
            reader = csv.reader(stream)
            header = next(reader, [])
            if not header:
                errs.append(f"{rel}: CSVの見出しがありません")
            for line,row in enumerate(reader,2):
                if len(row)!=len(header) or not any(x.startswith("https://") for x in row):
                    errs.append(f"{rel} {line}行: CSVの列数または出典を確認してください")
                references.extend((rel,x) for x in row if x.startswith(base+"/"))
    search = dist / "static" / "search.json"
    destinations = set()
    for entry in json.loads(search.read_text(encoding="utf-8")):
        url = entry[2]
        if not url.startswith("/") or url.startswith("//"):
            errs.append(f"検索結果に外部リンク {url}")
        if url in destinations:
            errs.append(f"検索結果に重複 {url}")
        destinations.add(url)
        references.append(("static/search.json", url))
    for rel, href in references:
        u = urlparse(urljoin(base + "/" + rel, href))
        if u.scheme not in ("https", "http") or u.netloc != origin.netloc:
            continue
        path = unquote(u.path) or "/"
        if origin.path and path.startswith(origin.path + "/"):
            path = path[len(origin.path):]
        target = dist / path.lstrip("/")
        if path.endswith("/"):
            target = target / "index.html"
        if ".." in target.parts or not target.is_file():
            errs.append(f"{rel}: 内部リンク切れ {href}")
            continue
        fragment = unquote(u.fragment)
        if fragment and target.suffix == ".html":
            anchors = ids[target.relative_to(dist).as_posix()]
            fragments = fragment[8:].split("+") if fragment.startswith("compare=") else [fragment]
            if any(part not in anchors for part in fragments):
                errs.append(f"{rel}: 移動先の id が無い {href}")
    for t, rels in titles.items():
        if len(rels) > 1: errs.append(f"同じ title: {t} {rels}")
    sm = (dist / "sitemap.xml").read_text(encoding="utf-8")
    locs = [e.text for e in ElementTree.fromstring(sm).findall("./{*}url/{*}loc")]
    if len(set(locs)) != len(locs):
        errs.append("sitemap のURLが重複しています")
    for url in sorted(set(locs) ^ expected):
        errs.append(f"sitemap と公開ページのURLが一致しません {url}")
    for loc in locs:
        path = loc[len(base):]
        target = dist / path.lstrip("/") / "index.html" if path.endswith("/") else dist / path.lstrip("/")
        if not target.exists(): errs.append(f"sitemap にあるが無い: {loc}")
    n_index = len([f for f in pages if f.name == "index.html"])
    if len(locs) != n_index: errs.append(f"sitemap {len(locs)} 件 と ページ {n_index} 件が合わない")
    for ics in ("calendar/japan.ics", "calendar/world.ics"):
        t = (dist / ics).read_text(encoding="utf-8") if (dist / ics).exists() else ""
        if "BEGIN:VCALENDAR" not in t: errs.append(f"{ics} が無いか壊れている")
    print(f"検査：ページ {len(pages)}・sitemap {len(locs)}・問題 {len(errs)}")
    for e in errs: print("  NG", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
