"""JAXAの競争入札を、通年または同一期間に限って比較する。契約日で数える。"""
from __future__ import annotations

from collections import defaultdict
import csv

from . import config, contract_stats, fiscal, market

# 契約検索に戻るリンクは原表や並べ替えに依存しないようにする。
SLUG = {
    "計算機・情報システム": "computing", "機器・物品の購入": "goods", "設備の保守・運転": "maintenance",
    "事務・研修・運営支援": "office", "機器の開発・製作": "fabrication", "ソフトの利用権": "licenses",
    "計画管理・安全・品質": "planning", "広報・教育・催し": "outreach", "施設管理・清掃・輸送": "facilities",
    "衛星・ISSの運用と観測": "operations", "試験・実験の支援": "test-support", "解析・ソフト開発": "software",
    "建物・土木・空調": "construction", "調査・検討": "studies", "通信回線・ネットワーク": "networks",
    "電力・電源設備": "power", "打上げ・射場作業": "launch", "その他": "unclear",
}
COLUMNS = ["仕事内容（UCHU分類）", "契約年度", "開始日", "終了日", "該当行数", "契約金額の中央値（円）",
           "1000万円未満の行数", "1000万円未満の割合（％）", "4月1日付の行数", "4月1日付の割合（％）",
           "総合評価の行数", "複数年度の記載がある行数", "原表（JAXA 様式3-3）", "確認日", "明細（UCHU）"]


def summarize(data, jump):
    if not data:
        return dict(n=0, mid=None, under=0, first=0, first_rate=None, rate=None, multi=0,
                    comprehensive=0, jump=jump)
    result = fiscal.facts(data)
    n = result["n"]
    first = sum(r["date"][5:] == "04-01" for r in data)
    return dict(**result, first=first, first_rate=market.pct(first, n), rate=market.pct(result["under"], n),
                multi=sum(r["multi"] for r in data), jump=jump)


def prepare(history):
    if set(history["categories"]) != set(SLUG) or len(set(SLUG.values())) != len(SLUG):
        raise ValueError("仕事別の集計区分を確認")
    spans = {}
    jumps = []
    for code, label, scope, jump in (
            ("fiscal", "2022〜2025年度の通年", "各年度の4月1日〜翌3月末", "fy-all-0"),
            ("common", "2022〜2026年の同じ期間", "各年の4月1日〜10月30日", "window")):
        data = [x for x in history["rows"] if code in x["span"].split("|")]
        years = sorted({x["year"] for x in data})
        groups = defaultdict(list)
        for r in data:
            groups[r["kind"], r["year"]].append(r)
            groups[r["kind"], None].append(r)
        rows = []
        for kind in history["categories"]:
            slug = SLUG[kind]
            def row(y):
                target = f"work-{code}-{slug}" + (("-" + y) if y else "")
                s = summarize(groups[kind, y], target)
                if s["n"]:
                    jumps.append(dict(id=target, kind=kind, span=code, year=y))
                return dict(**s, kind=kind, slug=slug, year=y)
            detail = [row(y) for y in years]
            rows.append(dict(**row(None), annual=detail))
        overall = summarize(data, jump)
        for field in ("n", "under", "first", "comprehensive", "multi"):
            if (sum(r[field] for r in rows) != overall[field]
                    or any(sum(t[field] for t in r["annual"]) != r[field] for r in rows)):
                raise ValueError("仕事別の合計行 " + field)
        spans[code] = dict(code=code, label=label, scope=scope, years=years, rows=rows, overall=overall,
                           file=contract_stats.PATH + "work-" + code + ".csv", length=len(rows)*len(years))
    return dict(spans=spans, jumps=jumps, choices=SLUG, checked=history["checked"])


def write(work, sources):
    for code, part in work["spans"].items():
        file = config.DIST_DIR / part["file"]
        with file.open("w", encoding="utf-8-sig", newline="") as out:
            w = csv.writer(out)
            w.writerow(COLUMNS)
            for row in part["rows"]:
                for r in row["annual"]:
                    y = r["year"]
                    last = y+"-10-30" if code == "common" else str(int(y)+1)+"-03-31"
                    link = (config.SITE_BASE_URL+"/nyusatsu/contracts/#"+r["jump"]) if r["n"] else ""
                    w.writerow([row["kind"], y, y+"-04-01", last, r["n"], r["mid"], r["under"], r["rate"],
                                r["first"], r["first_rate"], r["comprehensive"], r["multi"], sources[y]["url"],
                                work["checked"], link])
