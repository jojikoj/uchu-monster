"""公開されたJAXAの物品・役務の競争入札を、相手方の名義別・契約年度別に集計する。"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from statistics import median

from . import config, statistics_index, work_stats


PATH = "nyusatsu/vendors/"
FILE = PATH + "by-year.csv"


def covered(rows, categories):
    """区分ごとの4年度間の登場回数。同じ年度に2行以上あっても1年度とする。"""
    scope = [r for r in rows if "fiscal" in r["span"] and r.get("vendor_id")]
    values = {}
    for category in [None, *categories]:
        groups = defaultdict(set)
        for r in scope:
            if not category or r["kind"] == category:
                groups[r["vendor_id"]].add(r["year"])
        counts = Counter(len(years) for years in groups.values())
        values[category or "all"] = dict(n=len(groups), years=[counts[k] for k in (1,2,3,4)],
                                         slug=work_stats.SLUG[category] if category else "")
    return values


def prepare(history, firms):
    keys = sorted(history["years"])
    jobs = history["categories"]
    records = defaultdict(list)
    same_name = defaultdict(set)
    for i, r in enumerate(history["rows"]):
        if r.get("vendor_id"):
            pid = r["vendor_id"]
            records[pid].append((i, r))
            same_name[r["party"]].add(pid)
    covered_years = covered(history["rows"], jobs)
    rows = []
    for key, values in records.items():
        entries = [r for _,r in values]
        latest, earliest = entries[0], entries[-1]
        titles = list(dict.fromkeys(r["party"] for r in entries))
        counts = Counter(r["year"] for r in entries)
        amounts = [r["price"] for r in entries]
        types = Counter(r["kind"] for r in entries)
        main = types.most_common(1)[0][0]
        median_price = median(amounts)
        if int(median_price) == median_price:
            median_price = int(median_price)
        namesakes = any(len(same_name[t])>1 for t in titles)
        slug = "party-" + str(key)
        org = {r["company"] for r in entries if r["company"]}
        if len(org)>1 or not all(titles) or not isinstance(key,int) or key<=0:
            raise ValueError("契約先の同一性 " + slug)
        company = next(iter(org), "")
        if company:
            firms[company]["party_ref"] = slug
        # 契約日で降順。表を絞ったときの中央値は元の各行から求める。
        detail = [[keys.index(r["year"]), jobs.index(r["kind"]), r["price"], int(r["window"]), i] for i,r in values]
        rows.append(dict(key=key, id=slug, title=titles[0], alternate=titles[1:],
                         detail=detail, same=namesakes, names=titles, count=len(values),
                         latest=latest["date"], earliest=earliest["date"], recent=latest["url"], job=main,
                         median=median_price, n_years=len(counts), years=[counts[y] for y in keys],
                         firm=company, tags=" ".join([firms[company]["name"],firms[company].get("name_en") or ""])
                         if company else "", titles="、".join(types)))
    if (set(records) != set(history["parties"]) or sum(v["count"] for v in rows)+history["omitted"]!=len(history["rows"])
            or len(keys)!=5 or keys[0]!="2022" or keys[-1]!="2026"):
        raise ValueError("契約先名義の対象期間と明細の照合")
    n = len(rows)
    covered_count = sum(r["count"] for r in rows)
    label = "JAXAの契約先と年度別の件数"
    desc = (f"JAXAの物品・役務の競争入札で契約先を表示できる{covered_count:,}行を{n:,}名義に整理。"
            "2022〜2025年度の通年と2026年4月1日〜10月30日の公表分。仕事内容と契約のある年数を選び、金額や元の契約を確認できます。")
    ld = statistics_index.schema(label, desc, PATH+"#method", [("公表名義の年度別集計", FILE)],
                                 [c["url"] for c in history["fiscal"]["summaries"].values() if c.get("source")] +
                                 [next(r["url"].split("#")[0] for r in history["rows"] if r["year"]==keys[-1])],
                                 ["契約行数","契約を確認できる年度の数","契約金額の中央値（円）"])
    return dict(path=PATH, key="vendors", title="JAXAの契約先を調べる", meta=label+"｜仕事別の契約金額と原表｜UCHU",
                description=desc, image=history["image"], checked=history["checked"], datasets=[ld], rows=rows,
                jobs=jobs, slugs=work_stats.SLUG, years=keys, article=history["path"], file=FILE,
                count=n, total=covered_count, omitted=history["omitted"], all_rows=len(history["rows"]),
                overlaps=sum(len(g)>1 for g in same_name.values()), distribution=covered_years)


def write(hub):
    out = config.DIST_DIR / FILE
    out.parent.mkdir(exist_ok=True, parents=True)
    base = config.SITE_BASE_URL+"/"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["契約先（収録範囲で直近の表記）","同じ名義の別表記","同じ表記を別に集計した名義あり",
                    *[y+"年度（行）" if y!="2026" else "2026年4月1日〜10月30日（行）" for y in hub["years"]],
                    "合計行数","契約がある年度の数","中央値（円）","主な仕事（最多、同数は直近順）","含まれる仕事の分類",
                    "対象内の最初の契約日","対象内の最新の契約日","最新行の原表（JAXA 様式3-3）","確認日","契約明細（UCHU）"])
        for x in hub["rows"]:
            w.writerow([x["title"]," ／ ".join(x["alternate"]),"あり" if x["same"] else "",
                        *x["years"],x["count"],x["n_years"],x["median"],x["job"],x["titles"],
                        x["earliest"],x["latest"],x["recent"],hub["checked"],base+hub["article"]+"#"+x["id"]])
