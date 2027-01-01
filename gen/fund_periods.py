"""基金の実施機関が示した予定を、採択日・評価結果と区別して表示する。"""
from __future__ import annotations

from collections import Counter
from datetime import date
import csv
import re

from . import config, industry

FILE = "industry/fund/plans.csv"
BOOKS = {"1": ("第一期", 8), "2": ("第二期", 11)}
WAITING = {"prep": "冊子で準備中", "notice": "冊子で契約締結・交付決定後に公表と記載"}


def format_period(raw, end=False):
    """年だけの情報に1月や12月を補わない。"""
    if raw == "grant" and not end:
        return "補助金交付決定日"
    if not re.fullmatch(r"20\d{2}(?:-\d{2}(?:-\d{2})?)?",raw) or (end and len(raw)<7):
        raise ValueError("基金の実施予定の年月 " + raw)
    parts = list(map(int,raw.split("-")))
    date(*parts, *([1]*(3-len(parts))))
    return "".join(str(v)+s for v,s in zip(parts,"年月日"))


def attach(rows, checked):
    data = industry.read("fund_schedules")
    if data["checked"] != checked or data["books"].keys()!=BOOKS.keys():
        raise ValueError("基金のPR資料の確認日と対象期")
    index = {row["id"]: row for row in rows}
    notes = data.get("period_notes", {}).copy()
    links, editions, counts = [], [], Counter()
    seen = set()

    def claim(key, period):
        r = index.get(key)
        if not r or r["period"]!=period or key in seen:
            raise ValueError("PR資料と採択課題の組合せ " + key)
        seen.add(key)
        return r

    for term, book in data["books"].items():
        period, first = BOOKS[term]
        url = book["url"]
        version = format_period(book["edition"]) + "版"
        if (not re.fullmatch(r"https://fund\.jaxa\.jp/content/uploads/[a-zA-Z0-9_-]+\.pdf",url)
                or len(book["edition"])!=7 or book["edition"]>checked[:7]
                or [x[0] for x in book["rows"]] != list(range(first,book["pages"]+1))):
            raise ValueError("PR資料の版とページを確認 " + period)
        links.append(url)
        covered = 0
        for page, keys, org, start, stop in book["rows"]:
            a, b = format_period(start), format_period(stop, end=True)
            if (not keys or (len(keys)>1 and keys!=["fund-46","fund-47"])
                    or (start!="grant" and start[:7]>stop[:7])
                    or (len(start)==len(stop)==10 and start>stop)):
                raise ValueError("基金の実施予定と資料の単位 " + period + str(page))
            for key in keys:
                r = claim(key,period)
                if r["org"]!=org:
                    raise ValueError("PR資料の代表機関 " + key)
                end_year = stop[:4]
                note = "同じ資料で補助・委託の2課題を紹介" if len(keys)>1 else "紹介あり"
                if key in notes:
                    edition, left, right, note = notes.pop(key)
                    if (edition, left, right) != (book["edition"], start, stop) or not note.strip():
                        raise ValueError("基金の期間の注記を再確認 " + key)
                r["plan"] = dict(url=url+"#page="+str(page), page=page, version=version, year=end_year,
                                 start=a, stop=b, status=note, annotated=note!="紹介あり")
                r["finish"] = "known|" + end_year
                r["search"] += " PRシート 実施予定 実施期間 研究期間 終了予定 " + a + " " + b
                counts[end_year] += 1
                covered += 1
        for key,(toc,kind) in book["pending"].items():
            if kind not in WAITING or not 3 <= toc < first:
                raise ValueError("紹介のない課題と目次のページ " + key)
            r = claim(key,period)
            r["plan"] = dict(url=url+"#page="+str(toc),page=toc,version=version,status=WAITING[kind])
            r["finish"] = "waiting"
        editions.append(dict(period=period, version=version, url=url, pages=len(book["rows"]),
                             covered=covered, left=len(book["pending"])))
    for r in rows:
        if r["id"] not in seen:
            if r["period"]!="第三期":
                raise ValueError("紹介冊子の対応を確認 " + r["id"])
            r["finish"] = "outside"
            r["plan"] = dict(status="今回の冊子の対象外")
    if notes:
        raise ValueError("基金の期間の注記に対応する課題なし")
    rename = data["rename"]
    old = index[rename["id"]]
    if old["org"]!="太陽金網株式会社" or not rename["source"].startswith("https://www.twc-net.co.jp/"):
        raise ValueError("採択時の代表機関と現在の名前を確認")
    old["rename"] = rename
    old["search"] += " " + rename["name"]
    return dict(file=FILE, books=editions, sources=links, count=sum(counts.values()), years=sorted(counts.items()),
                waiting=len(seen)-sum(counts.values()), other=len(rows)-len(seen), max=max(counts.values()),
                peak=min(k for k,n in counts.items() if n==max(counts.values())), sheets=sum(v["pages"] for v in editions))


def write(fund):
    target = config.DIST_DIR / FILE
    target.parent.mkdir(parents=True,exist_ok=True)
    base = config.SITE_BASE_URL + "/" + fund["path"]
    with target.open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["期","分野","代表機関（採択時）","課題の要約","採択結果の公表日","開始予定","終了予定",
                         "終了予定の暦年","冊子の掲載状況","資料の版","PR資料または目次","採択結果","課題ページ",
                         "確認日","採択課題（UCHU）"])
        for r in fund["rows"]:
            p = r["plan"]
            writer.writerow([r["period"],r["field"],r["org"],r["title"],r["date"],p.get("start"),
                             p.get("stop"),p.get("year"),p["status"],p.get("version"),p.get("url"),
                             r["pdf"],r["url"],fund["checked"],base+"#"+r["id"]])
