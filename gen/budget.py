"""国の宇宙関係予算。全府省の集計と個別の政府案は集計し直さず、出典単位で扱う。"""
from __future__ import annotations

import csv
from collections import Counter
from decimal import Decimal

from . import config, industry, research

PATH = "industry/budget/"
HISTORY = PATH + "initial-plans.csv"
COMPARISON = PATH + "agencies.csv"
VIEWS = [
    ("base", "2026年度当初と前年度補正など", ("2026年度当初", "2025年度補正", "2026年度基金関係執行予定額"),
        ("initial", "sup", "fund")),
    ("request", "2027年度の概算要求等", ("要求・要望枠", "投資枠", "2027年度基金関係執行予定額"),
        ("regular", "growth", "fund")),
]


def prepare(articles, sectors):
    source = industry.read("space_budget")
    aggregate = source["total"]
    by_year = source["history"]
    if [r["year"] for r in by_year] != list(range(2022, 2027)) or len(source["agencies"]) != 13:
        raise ValueError("予算原表の対象年度・府省数")
    for r in by_year:
        # 2024年度は基金を含む「当初予算案等」。2025年度の丸め誤差は原表どおり。
        gap = r["total"] - r["initial"] - r["sup"] - (r["fund"] or 0)
        if gap != (-1 if r["year"] == 2025 else 0) or not r["url"].startswith("https://www8.cao.go.jp/"):
            raise ValueError("当初予算案の内訳 " + str(r["year"]))
    if any(aggregate["base"][k] != by_year[-1][k] for k in ("total", "initial", "sup", "fund")):
        raise ValueError("前年度欄と当初予算資料の不一致")
    views = {}
    for stage, name, headings, dims in VIEWS:
        rows = []
        for row in [*source["agencies"], aggregate]:
            value = row[stage]
            if value["total"] is None:
                continue
            parts = [value[k] for k in dims]
            if abs(sum(v or 0 for v in parts) - value["total"]) > 1:
                raise ValueError(row["name"] + "の予算内訳")
            rows.append(dict(name=row["name"], amount=value["total"], parts=parts,
                             pending=stage=="request" and row["pending"]))
        footer = rows.pop()
        if len({x["name"] for x in rows}) != len(rows):
            raise ValueError("予算の府省名の重複")
        views[stage] = dict(title=name, columns=headings, footer=footer,
                            rows=sorted(rows, key=lambda r: -r["amount"]))
    maximum = max(x["amount"] for view in views.values() for x in view["rows"])
    rows = source["programs"]
    research.validate(rows, source["checked"])
    for r in rows:
        sector = sectors[r["sector"]]
        r["field"] = sector["name"]
        if not isinstance(r["million"], int) or r["million"] <= 0 or not r["url"].endswith("#page="+str(r["page"])):
            raise ValueError("政府案の金額または出典 " + r["id"])
        r["value"] = f'{Decimal(r["million"])/100:,f}'
        if r.get("goal"):
            r["goal_url"] = source["plan"]+"#page="+str(r["plan_page"])
        r["search"] = " ".join([r["org"], r["field"], r["summary"], r.get("goal", ""), "2027年度 令和9年度 宇宙予算 予算案"])
        sector.setdefault("budget", []).append({key:r[key] for key in ("id","title","org","value","stage")})
    return dict(key="budget", path=PATH, title="日本の宇宙関係予算", rows=rows, summary=source,
                meta="日本の宇宙関係予算｜2027年度政府案の事業・概算要求と府省別の内訳｜UCHU",
                description="日本の宇宙予算を府省別・事業別に整理。2027年度の予算案から、打ち上げ、光通信、衛星開発などの事業と目標を読みます。"
                            "概算要求と予算案の区別、2022〜2026年度の公表値、当初・補正・基金の内訳とCSV。",
                image=articles["space-market-structure"]["img"], checked=source["checked"],
                views=views, maximum=maximum, file=COMPARISON, archive=HISTORY, peak=max(r["total"] for r in by_year),
                fields=Counter(x["field"] for x in rows), offices=Counter(x["org"] for x in rows),
                keywords="宇宙産業 宇宙予算 宇宙開発予算 宇宙政策 政府予算 宇宙関係予算 予算案 令和9年度 2027年度 概算要求 宇宙戦略基金 内閣府 "
                         "当初予算 補正予算 予算推移 予算額 日本成長戦略 宇宙支出 省庁別")


def write(page):
    """段階の違う金額の合計行を作らない。公表された合計は本文で確認できる。"""
    src = page["summary"]
    out = config.DIST_DIR / COMPARISON
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["府省", "2027年度概算要求等（事項要求除く・億円）","2027要求・要望枠（億円）","2027投資枠（億円）",
                    "2027基金関係執行予定（億円）","別途事項要求","前年度計（億円）","2026当初（億円）",
                    "2025補正（億円）","2026基金関係執行予定（億円）","注記","出典"])
        for r in src["agencies"]:
            a,b = r["request"],r["base"]
            w.writerow([r["name"],a["total"],a["regular"],a["growth"],a["fund"],"あり" if r["pending"] else "",
                        b["total"],b["initial"],b["sup"],b["fund"],"原表の横線は空欄。四捨五入、合計差あり。"+("金額は歳出予定額。契約額とは異なる。" if r["name"]=="防衛省" else ""),src["request"]+"#page=1"])
    with (config.DIST_DIR / HISTORY).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["年度","当初予算案等（億円）","前年度補正（億円）","基金関係執行予定の別掲（億円）","原表合計（億円）","注記","出典"])
        for r in src["history"]:
            note = {2023:"経済安全保障重要技術育成プログラムは金額に含まれない",
                    2024:"当初予算案等に基金の執行予定307億円を含む",2025:"四捨五入の関係で合計は内訳の和より1億円少ない"}
            w.writerow([r["year"],r["initial"],r["sup"],r["fund"],r["total"],note.get(r["year"],""),r["url"]+"#page=1"])
