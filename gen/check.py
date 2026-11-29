"""公開前の検査。1つでも落ちたら終了コード1（GitHub Actions はここで止まり、公開しない）。

旧サイトでは、テンプレート由来の404や noindex の付け間違いを何週間も出荷していた
（memory feedback_silent_failures）。生成物の全部を毎回見る。
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

from . import config


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = None; self._in_title = False; self.h1 = 0; self.desc = None; self.canon = None
        self.robots = None; self.links = []; self.ld = []; self._in_ld = False; self._buf = ""
    def handle_starttag(self, tag, a):
        a = dict(a)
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
    for f in pages:
        rel = f.relative_to(dist).as_posix()
        text = f.read_text(encoding="utf-8")
        p = P(); p.feed(text)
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
            try: json.loads(j)
            except Exception as e: errs.append(f"{rel}: 構造化データが壊れている {e}")
        for href in p.links:
            if href.startswith(("mailto:", "webcal:", "#", "javascript:")): continue
            u = urlparse(href)
            if u.scheme in ("http", "https") and not href.startswith(base): continue
            path = u.path
            if href.startswith(base): path = urlparse(href[len(base):] or "/").path or "/"
            if not path.startswith("/"): continue
            target = dist / path.lstrip("/")
            if path.endswith("/"): target = target / "index.html"
            if not target.exists(): errs.append(f"{rel}: 内部リンク切れ {href}")
    for t, rels in titles.items():
        if len(rels) > 1: errs.append(f"同じ title: {t} {rels}")
    sm = (dist / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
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
