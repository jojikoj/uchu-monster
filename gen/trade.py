"""実績は契約日、予定は公告時期を使う。両者を足したり予定金額を推定したりしない。"""
from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from datetime import date
from statistics import median

from . import contract_stats, fiscal, industry, research


HISTORY = "nyusatsu/contracts/"
PLAN = "nyusatsu/forecast/"


def statistics(rows, n_bands):
    counts = Counter(r["band"] for r in rows)
    return dict(count=len(rows), median=median(r["price"] for r in rows) if rows else None,
                low=sum(r["price"] < 10_000_000 for r in rows),
                comprehensive=sum(r["method"] == "総合評価" for r in rows),
                bands=[counts[k] for k in range(n_bands)])


def compare(rows, years, n_bands):
    """50通りの件数、金額帯内訳、中央値、評価方式を別集計と照合。"""
    for year, report in years.items():
        annual = [r for r in rows if r["year"] == year]
        for interval, controls in report["periods"].items():
            months = contract_stats.MONTHS.get(interval) or [int(interval)]
            selected = [r for r in annual if r["month"] in months]
            calc = statistics(selected, n_bands)
            for field in ("count", "median", "bands", "comprehensive"):
                if calc[field] != controls[field]:
                    raise ValueError(f"{year} {interval} {field} 契約金額の別集計と不一致")


def history(players, examples, articles):
    source = industry.read("contract_work")
    controls = industry.read("contract_fiscal")
    maker = set(controls["maker"])
    years = industry.read("contract_periods")
    subjects = industry.read("contract_subjects")
    multi = set(subjects["multi"])
    limits = [k * 10000 for k in examples["limits"]]
    old = {e["id"]: e for e in examples["examples"]}
    rows, lookup = [], {}
    parties = {}
    if source["columns"] != ["date","no","page","price","party","kind","title","method","party_key"]:
        raise ValueError("契約表の形式")
    for stamp, no, page, price, party, kind, title, method, party_key in source["contracts"]:
        day = date.fromisoformat(stamp)
        year = fiscal.year_of(day)
        key = f"{year}-{no}"
        annual = controls["years"].get(year)
        window = "04-01" <= stamp[5:] <= "10-30"
        first, last = (annual or years[year])["pages"]
        high = annual["last_no"] if annual else years[year]["high"]
        if (key in lookup or not first <= page <= last or price <= 0 or not isinstance(price, int)
                or not 0 < no <= high or (not annual and not window)
                or kind not in source["categories"] or method not in ("総合評価", "価格評価")
                or not isinstance(party_key, int) or party_key < 0 or bool(party_key) != bool(party)
                or not title or any(c in party for c in ("@", "〒", "http:","https:"))):
            raise ValueError(key + " 契約実績の入力")
        match = source["companies"].get(party)
        record = dict(id="contract-" + key, year=year, date=stamp, no=no, page=page, price=price,
                      party=party, kind=kind, title=title, method=method, band=bisect_right(limits,price),
                      month=day.month, url=years[year]["url"] + "#page=" + str(page), company=match)
        period = ["common" if window else "after"]
        if annual:
            period.append("fiscal")
        record.update(span="|".join(period), window=window, maker=key in maker)
        record["scope"] = subjects["terms"].get(key, "")
        record["multi"] = key in multi
        if party_key:
            entry = parties.setdefault(party_key, dict(names=[]))
            if party not in entry["names"]:
                entry["names"].append(party)
            record["vendor_id"] = party_key
        if year == "2026" and no in old:
            ref = old.pop(no)
            if (ref["party"].replace("‐", "-") != party.replace("‐", "-")
                    or any(ref[k] != record[k] for k in ("price", "page", "date", "method"))):
                raise ValueError("従来の事例を確認 " + key)
            record["example"] = True
            record["other_title"] = ref["work"]
        if match:
            c = players[match]
            c["trade_count"] = c.get("trade_count",0) + 1
            if c["trade_count"] == 1:
                record["anchor"] = "by-" + match
        rows.append(record)
        lookup[key] = record
    if not multi <= subjects["terms"].keys() <= lookup.keys() or len(multi) != len(subjects["multi"]):
        raise ValueError("契約の件名にある期間と対象行を確認")
    if old or len(set(source["categories"])) != len(source["categories"]):
        raise ValueError("既存の事例と分類を見直してください")
    for r in rows:
        if r.get("vendor_id"):
            p = parties[r["vendor_id"]]
            r["same"] = " ".join(n for n in p["names"] if n != r["party"])
    n_bands = len(examples["labels"])
    common = [r for r in rows if r["window"]]
    compare(common, years, n_bands)
    if not maker <= lookup.keys() or len(maker) != len(controls["maker"]):
        raise ValueError("原表の製作の対象行と照合")
    report = fiscal.prepare(rows, controls, years)
    overall = statistics(rows, n_bands)
    counts = Counter(r["kind"] for r in rows)
    by_kind = [(k, statistics([r for r in rows if r["kind"]==k], n_bands)) for k in source["categories"]]
    focus = {"試験・実験の支援": "test-support", "機器の開発・製作": "fabrication", "設備の保守・運転": "maintenance"}
    featured = {k: dict(**stats, slug=focus[k]) for k, stats in by_kind if k in focus}
    return dict(key="contracts", title="JAXAの契約を調べる", path=HISTORY, rows=rows, by_id=lookup, counts=counts,
                stats=overall, parties=parties, multi=len(multi), fiscal=report,
                windows=len(common), months=fiscal.MONTHS, described=len(subjects["terms"]),
                labels=examples["labels"], years=sorted(years,reverse=True), checked=source["checked"],
                names=sorted(((k,c["name"]) for k,c in players.items() if c.get("trade_count")),key=lambda z:z[1]),
                categories=source["categories"], featured=featured, omitted=sum(not r["party"] for r in rows),
                image=articles["japan-manufacturing-strengths"]["img"],
                meta="JAXAの契約検索｜仕事内容・契約先別の金額と中央値｜UCHU",
                description=f"JAXAの物品・役務の競争入札、2022〜2025年度の通年と2026年4月1日〜10月30日、計{len(rows):,}行。"
                            f"仕事内容を{len(counts)}区分に整理し、企業・契約年・金額帯・評価方式で検索。原表と金額分布を確認できます。")


def forecast(trade, articles, today):
    source = industry.read("jaxa_forecast")
    rows = source["rows"]
    if [x["no"] for x in rows] != list(range(1, len(rows)+1)):
        raise ValueError("公告予定の番号を確認してください")
    months = {f"2027-0{n}": f"{n}月" for n in (1, 2, 3)}
    count = Counter()
    for r in rows:
        r["url"] = source["source"] + "#page=" + str(r["page"])
        r["field"] = source["categories"][r["category"]]
        r["official"] = source["lookup"][r["group"]]
        if (not r["month"] or set(r["month"]) - months.keys() or not 1 <= r["page"] <= 11
                or not r["places"] or not r["official"]["url"].startswith("https://")
                or not r["method"].startswith(r["group"])):
            raise ValueError(r["id"] + " 公告予定を確認してください")
        r["facilities"] = ["内之浦宇宙空間観測所" if p=="内之浦宇宙センター" else p for p in r["places"]]
        if not r.get("quantity") or not r.get("delivery"):
            raise ValueError("公告予定の数量・納期 " + r["id"])
        r["due"] = {"TBD":"未定", "2027年9月31日":"日付に不整合あり（原表参照）"}.get(r["delivery"], r["delivery"])
        r["earlier"] = r["month"][-1] < today.strftime("%Y-%m")
        count["|".join(r["month"])] += 1
        r["history"] = [trade["by_id"][key] for key in r.get("examples", [])]
        for x in r["history"]:
            if "plan" in x or x["date"][:7] >= r["month"][0]:
                raise ValueError(r["id"] + " 参考事例の選定を見直してください")
            x["plan"] = r["id"]
            if not x["scope"]:
                raise ValueError(r["id"] + " 参考例の件名で対象期間を確認")
        r["search"] = " ".join([r["method"], r["when"], *r["places"], *r["facilities"], *r.get("terms",[]),
                                "No."+str(r["no"]), r["due"], r["quantity"], r.get("starts",""),
                                "派遣" if r.get("dispatch") else ""])
    research.validate(rows, source["checked"])
    date_key = today.strftime("%Y-%m")
    return dict(key="forecast", title="JAXAの公告予定", path=PLAN, rows=rows, checked=source["checked"],
                meta="JAXAの公告予定｜2027年1〜3月の仕事・予定時期と過去の契約例｜UCHU",
                description=f"JAXAが公表した2026年度第4四半期の公告予定{len(rows)}件を、時期・仕事・契約方式・主な場所で検索。"
                            "近い仕事の過去の契約例や、正式な入札公告を確かめる窓口も紹介します。",
                image=articles["jaxa-nyusatsu"]["img"], count=count, months=months, src=source,
                places=Counter(p for x in rows for p in x["facilities"]).most_common(),
                methods=Counter(x["method"] for x in rows), fields=Counter(x["field"] for x in rows),
                previous=date_key > source["period"]["to"], near=sum(bool(r["history"]) for r in rows),
                cross=sum(len(r["history"]) for r in rows), maintenance=today <= date(2027, 1, 1),
                dispatch=sum(bool(r.get("dispatch")) for r in rows))
