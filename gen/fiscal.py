"""通年の契約を、年度と実際の締結月を分けて検証し、記事・CSV・比較表に使う。"""
from __future__ import annotations

import csv
from datetime import date
from statistics import median

from . import config

MONTHS = (4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3)
FILE = "nyusatsu/statistics/fiscal-months.csv"


def year_of(day: date) -> str:
    return str(day.year - (1 if day.month < 4 else 0))


def facts(rows):
    mid = median(r["price"] for r in rows)
    return dict(n=len(rows), mid=int(mid) if mid==int(mid) else mid,
                comprehensive=sum(r["method"]=="総合評価" for r in rows),
                under=sum(r["price"]<10_000_000 for r in rows), maker=sum(r["maker"] for r in rows))


def prepare(contracts, controls, years):
    # 各年度の件数と金額は別途集計した検査値でも確認する。
    annual = [r for r in contracts if r["year"] in controls["years"]]
    summaries = {}
    for year in ["all", *sorted(controls["years"],reverse=True)]:
        src = controls["years"].get(year)
        items = [r for r in annual if not src or r["year"]==year]
        if src and (len(items)!=src["ok"] or src["rows"]!=src["change"]+src["unit"]+src["nonpos"]+len(items)):
            raise ValueError("通年の対象行と除外数を照合 " + year)
        months = []
        for month in (0,*MONTHS):
            sample = [r for r in items if not month or r["month"]==month]
            x = facts(sample)
            if src and list(x.values()) != src["months"][str(month)]:
                raise ValueError(f"{year}年度 {month}月 金額と件数の別集計と不一致")
            label = f"{month}月" if not src or not month else f"{int(year)+(month<4)}年{month}月"
            x.update(year=year, month=month, label=label if month else "合計", jump=f"fy-{year}-{month}")
            months.append(x)
        summaries[year] = dict(all=months[0],monthly=months[1:],title=year+"年度" if src else "2022〜2025年度",
                most=max(x["n"] for x in months[1:]),source=src, url=years[year]["url"] if src else "")
    after = [x for x in annual if not x["window"]]
    return dict(summaries=summaries, checked=controls["checked"], file=FILE, count=len(annual), later=facts(after),
                first=sum(r["date"].endswith("-04-01") for r in annual))


def write(report):
    """月集計48行のみ。2026年度の速報値や計の行を月の行に混ぜない。"""
    dest = config.DIST_DIR / FILE
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8-sig", newline="") as fh:
        csv_out = csv.writer(fh)
        csv_out.writerow(["契約年度", "西暦年", "契約月", "対象行数", "中央値（円）", "1000万円未満の行数", "総合評価の行数",
                          "件名に製作を含む行数", "出典PDF", "資料確認日", "絞り込んだ契約"])
        for y, summary in sorted(report["summaries"].items()):
            if y=="all":
                continue
            for r in summary["monthly"]:
                csv_out.writerow([y,int(y)+(r["month"]<4),r["month"],r["n"],r["mid"],r["under"],r["comprehensive"],
                                  r["maker"],summary["url"],report["checked"],
                                  config.SITE_BASE_URL+"/nyusatsu/contracts/#"+r["jump"]])
