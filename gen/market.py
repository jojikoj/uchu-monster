"""分野別の取引経路と統計。機器売上、国内の目標、世界の商業衛星を別々に扱う。"""
from __future__ import annotations

import csv
from decimal import Decimal, ROUND_HALF_UP

from . import config, industry

PATH = "industry/"
SHEET = PATH + "sales-japan.csv"
TITLE = "宇宙産業マップ"
DESCRIPTION = ("宇宙産業の市場規模と商流を、ロケット、衛星、地上局、測位、地球観測、月探査などの分野別に解説。"
               "国内の分野別売上、世界の衛星産業、取引先候補、採択課題、部品仕様や実際の契約金額をたどれます。")


def pct(value, total):
    return str((Decimal(100 * value) / total).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def indicators(src):
    years = []
    for year, total, *parts in src["japan"]:
        if years and year != years[-1]["year"] + 1:
            raise ValueError("未調査年度は省かず値を空欄にする")
        if total is None:
            if any(n is not None for n in parts):
                raise ValueError(year)
            years.append(dict(year=year, total=None, parts=parts, shares=[]))
            continue
        if len(parts) != 3 or not all(type(n) is int and n > 0 for n in [total, *parts]) or sum(parts) != total:
            raise ValueError(f"{year}年の宇宙機器売上と内訳の不一致")
        years.append(dict(year=year, total=total, parts=parts, shares=[pct(n, total) for n in parts]))
    totals = [x for x in years if x["total"]]
    previous, current = totals[-2:]
    for y in totals:
        y["relative"] = pct(y["total"], max(t["total"] for t in totals))
    def vector(r):
        return [r["total"], *r["parts"]]
    delta = [c - p for c, p in zip(vector(current), vector(previous))]
    if sum(r[2] for r in src["global"]) != src["global_total"] or src["global_total"] >= src["space_total"]:
        raise ValueError("世界の商業衛星産業の集計範囲を確認してください")
    world = [dict(name=name, related=sector, value=v, share=pct(v, src["global_total"]))
             for name, sector, v in src["global"]]
    return dict(years=years, previous=previous, current=current, change=delta,
                global_rows=world, source=src, csv=SHEET, labels=src["japan_columns"][2:])


def sections(directory, catalog, needs):
    """編集部指定のIDだけを関連付け、同じ事業で納入・受注したとはみなさない。"""
    sheets = industry.read("sector_map")
    players = {c["id"]: c for c in directory["companies"]}
    products = {r["id"]: r for r in catalog["rows"]}
    contracts = {r["id"]: r for r in industry.read("award_examples")["examples"]}
    cats = {c["id"]: c for c in directory["cats"]}
    if len(set(s["id"] for s in sheets)) != len(sheets):
        raise ValueError("産業分野が重複")
    for item in sheets:
        item["players"] = [players[k] for k in item["players"]]
        item["category"] = cats[item["cat"]]
        item["source"] = item["players"][0]["url"]
        item["products"] = [products[k] for k in item["products"]]
        item["needs"] = [needs["by_id"][k] for k in item["needs"]]
        item["awards"] = [contracts[k] for k in item["awards"]]
        if any(x["field"] == "航空" for x in item["needs"]):
            raise ValueError("航空のみの項目は宇宙産業の事例に含めません")
    return sheets


def prepare(directory, catalog, needs, guides):
    facts = indicators(industry.read("market"))
    sectors = sections(directory, catalog, needs)
    articles = {g["slug"]: g for g in guides}
    for s in sectors:
        s["article"] = articles[s["guide"]]["short"]
    if {k for r in facts["global_rows"] for k in r["related"]} - {s["id"] for s in sectors}:
        raise ValueError("世界統計の分野名を確認してください")
    return dict(facts=facts, sectors=sectors, title=TITLE, path=PATH, description=DESCRIPTION,
                image=articles["space-supplier-contacts"]["img"])


def write(facts):
    dest = config.DIST_DIR / SHEET
    dest.parent.mkdir(exist_ok=True, parents=True)
    src = facts["source"]
    with dest.open("w", encoding="utf-8-sig", newline="") as out:
        emit = csv.writer(out).writerow
        emit([*src["japan_columns"], *[s + "の割合（%）" for s in facts["labels"]], "単位（金額）", "調査", "出典", "資料確認日"])
        for y in facts["years"]:
            emit([y["year"], y["total"], *y["parts"], *(y["shares"] or [None]*3), src["japan_unit"],
                  "未実施" if not y["total"] else "日本航空宇宙工業会・表1", src["survey"], src["checked"]])


def schema(page):
    ld = industry.collection(TITLE, PATH, [(s["name"], PATH + "#" + s["id"]) for s in page["sectors"]])
    src = page["facts"]["source"]
    ld[0].update(description=DESCRIPTION)
    ld.append({"@context":"https://schema.org", "@type":"Dataset", "name":"国内宇宙機器の売上高・構成比",
               "description":"日本航空宇宙工業会の分野別売上高から算出した飛翔体、地上施設、ソフトウェアの売上構成比。2023年度は調査なし。",
               "creator":{"@type":"Organization","name":"UCHU編集部"}, "isAccessibleForFree":True,
               "isBasedOn":src["survey"], "url":config.SITE_BASE_URL + "/" + PATH + "#market", "inLanguage":"ja",
               "distribution":{"@type":"DataDownload","encodingFormat":"text/csv",
                               "contentUrl":config.SITE_BASE_URL + "/" + SHEET}})
    return ld
