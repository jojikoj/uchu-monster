"""地球観測衛星。号機ごとの履歴と、会社が独自の基準で発表する運用機数を分ける。"""
from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import date
from urllib.parse import urlsplit

from . import config, industry, research, statistics_index

PATH = "industry/fleet/"
FILE = PATH + "fleet.csv"
HEADERS = [
    "企業", "シリーズ", "観測方式", "衛星", "愛称・補足", "打ち上げ日（日本時間）", "軌道投入",
    "各社の指標", "指標の基準日", "指標の公表日", "公表機数への算入", "各社の算入条件",
    "公表状況", "状況の公表日", "補足", "打ち上げ資料", "状況の資料", "補足資料", "機数の資料", "算入条件の資料",
    "資料確認日", "UCHU",
]
FAILED = "軌道投入できず"
EXCLUDED = {FAILED, "実証機", "運用終了", "商用運用終了"}


def ledger(doc):
    checked = date.fromisoformat(doc["checked"])
    sources = doc["sources"]
    for key, href in sources.items():
        url = urlsplit(href)
        if url.scheme != "https" or not url.hostname or any(c.isspace() for c in href):
            raise ValueError("衛星の出典 " + key)
    used, names = set(), set()
    rows = []
    for firm in doc["firms"]:
        who = firm["id"]
        on = date.fromisoformat(firm["on"])
        if who in used or not on <= date.fromisoformat(firm["released"]) <= checked:
            raise ValueError("運用指標の日付・企業 " + who)
        used.add(who)
        units = firm["units"]
        if sum(1 for r in units if r["included"]) != firm["count"]:
            raise ValueError("公表機数と内訳が不一致 " + who)
        firm["metric"] = sources[firm["source"]]
        firm["rule"] = sources[firm["basis"][1]] if firm.get("basis") else firm["metric"]
        for optional in ("extra", "product"):
            if optional in firm:
                sources[firm[optional][1]]
        for unit in units:
            uid, title, stage = unit["id"], unit["title"], unit["stage"]
            start = date.fromisoformat(unit["date"])
            after = start > on
            if uid in used or title in names or not re.fullmatch(r"[a-z0-9-]+", uid):
                raise ValueError("号機の重複またはID " + uid)
            if not start <= date.fromisoformat(unit["asof"]) <= checked:
                raise ValueError("状況の公表日 " + uid)
            if type(unit["included"]) is not bool or (unit["included"] and (after or stage in EXCLUDED)):
                raise ValueError("公表機数に含められない機体 " + uid)
            used.add(uid)
            names.add(title)
            inside = "算入" if unit["included"] else "基準日後の打ち上げ" if after else "対象外"
            extra = sources[unit["ref"][1]] if unit.get("ref") else ""
            aliases = [title, unit["alias"], firm["family"], firm["sensor"], firm["name"]]
            if who == "synspective":
                aliases.append("シンスペクティブ")
                if title.endswith("機目"):
                    aliases.append(title.replace("機目", "号機"))
            if who == "qps":
                aliases.extend(["iQPS", "キューピーエス", title.replace(" ", "")])
            if who == "axelspace":
                aliases.extend(["Axelspace", "AxelGlobe", "グルース", title.replace("GRUS", "グルース")])
            rows.append(dict(unit, firm=firm, year=unit["date"][:4], inside=inside,
                reached="未達" if stage == FAILED else "成功", keywords=" ".join(aliases),
                launch_url=sources[unit["launch"]], status_url=sources[unit["status"]], extra_url=extra,
                url=config.SITE_BASE_URL + "/" + PATH + "#" + uid))
    return sorted(rows, key=lambda r:r["date"], reverse=True)


def prepare(firms, articles):
    doc = industry.read("fleet")
    groups = doc["firms"]
    for group in groups:
        firm = firms[group["id"]]
        group["name"] = firm["name"]
        firm["fleet"] = group["family"]
    rows = ledger(doc)
    totals = Counter((r["year"], r["firm"]["id"]) for r in rows)
    annual = []
    for year in sorted({r["year"] for r in rows}, reverse=True):
        numbers = [totals[year, g["id"]] for g in groups]
        annual.append(dict(year=year, numbers=numbers, count=sum(numbers)))
    deployed = sum(r["stage"] != FAILED for r in rows)
    title = "地球観測衛星の打ち上げと運用状況"
    desc = (f"国内{len(groups)}社のQPS-SAR・StriX・GRUSを号機別に掲載。"
            f"全{len(rows)}機のうち{deployed}機が軌道に入りました。各社が運用機数をどう数えるか、画像の提供はどこまで進んだかを追えます。")
    dataset = statistics_index.schema(title, desc, PATH+"#method", [("号機別の状況と出典", FILE)],
        list(dict.fromkeys(doc["sources"].values())), ["衛星名", "打ち上げ日", "軌道投入", "指標の基準日", "公表状況"])
    return dict(path=PATH, key="fleet", title=title, description=desc, rows=rows, headers=HEADERS, file=FILE,
                meta="日本の地球観測衛星は何機？ QPS-SAR・StriX・GRUSの打ち上げと運用状況｜UCHU",
                groups=groups, checked=doc["checked"], sources=doc["sources"], annual=annual,
                stages=Counter(r["stage"] for r in rows), deployed=deployed, datasets=[dataset],
                image=research.cover(articles, "satellite-image-archive"))


def index(page, add):
    add("地球観測衛星", page["title"], PATH, page["description"],
        "国内 日本 人工衛星 衛星コンステレーション 何機 衛星数 商用運用 機数 比較 一覧 レーダー SAR衛星 光学衛星")
    for g in page["groups"]:
        add("地球観測衛星", g["name"]+"の"+g["family"]+"は何機？", PATH+"#"+g["id"],
            f'{g["on"]}時点で{g["count"]}機（{g["label"]}）。'+g["definition"],
            g["sensor"]+" 衛星 軌道上 打ち上げ 運用機数 商用 画像提供 稼働数 何機 衛星数")
    for r in page["rows"]:
        detail = (r["alias"]+"。") if r["alias"] else ""
        add("衛星の号機", r["title"], PATH+"#"+r["id"], detail+r["date"]+"打ち上げ。"+r["note"],
            r["keywords"]+" "+r["stage"])


def write(page):
    path = config.DIST_DIR / FILE
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        for r in page["rows"]:
            g = r["firm"]
            writer.writerow([
                g["name"], g["family"], g["sensor"], r["title"], r["alias"], r["date"], r["reached"],
                g["label"], g["on"], g["released"], r["inside"], g["definition"], r["stage"], r["asof"], r["note"],
                r["launch_url"], r["status_url"], r["extra_url"], g["metric"], g["rule"], page["checked"], r["url"],
            ])
