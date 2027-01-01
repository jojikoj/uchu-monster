"""企業発表で当事者と役割が分かる仕事を、発表をまたいで1案件にまとめる。"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import date
import re
from urllib.parse import urlparse

from . import config, industry, research, statistics_index

PATH = "industry/deals/"
FILE = PATH + "deals.csv"
STAGES = ("契約・受注", "開発・製造", "試験・搭載", "運用・実証結果", "合意解約")
ROLES = {
    "衛星調達": ("衛星メーカー", "調達側"),
    "輸送契約": ("輸送・手配", "依頼側"),
    "製作依頼": ("部品の製作", "依頼側"),
    "技術協力": ("技術協力", "開発側"),
    "製作協力": ("製作", "事業の実施側"),
    "搭載実績": ("搭載機器", "衛星メーカー"),
    "実証サービス": ("実証の受託", "機器の開発"),
    "共同開発": ("共同開発", "共同開発"),
    "放出サービス": ("放出の手配", "衛星の開発"),
    "地上局利用": ("地上局の提供", "利用側"),
    "回線利用": ("衛星回線の提供", "利用側"),
    "販売提携": ("データの提供", "販売パートナー"),
    "販売代理": ("サービスの提供", "国内代理店"),
}


def prepare(firms, sectors, products, articles):
    src = industry.read("deals")
    checked = date.fromisoformat(src["checked"])
    rows, others = src["rows"], src["others"]
    affiliates = src["affiliates"]
    if set(affiliates) - set(others) or set(affiliates.values()) - set(firms):
        raise ValueError("現地法人と国内企業の組合せ")
    if set(others) & set(firms):
        raise ValueError("企業一覧との重複。名義を確認してください")
    catalog = {p["id"]: p for p in products}
    partners = defaultdict(list)
    links = []
    labels = {**others, **{k: p["name"] for k, p in firms.items()}}
    for r in rows:
        a, b = r["left"], r["right"]
        if not ({a, b} & (firms.keys() | affiliates.keys())) or a == b or r["sector"] not in sectors:
            raise ValueError("関連企業・分野 " + r["id"])
        for party in (a, b):
            if not labels.get(party) or not re.fullmatch("[a-z0-9-]+", party):
                raise ValueError("取引・協業先の表記 " + party)
        if not r["note"] or not r["refs"] or r["stage"] not in STAGES or r["relation"] not in ROLES:
            raise ValueError("企業間の仕事 " + r["id"])
        if len({ref["url"] for ref in r["refs"]}) != len(r["refs"]):
            raise ValueError("同じ発表を重複掲載 " + r["id"])
        previous = ""
        for ref in r["refs"]:
            day = ref["date"]
            target = urlparse(ref["url"])
            if (not ref["org"] or not ref["action"] or target.scheme != "https" or not target.hostname or
                    (day and (date.fromisoformat(day).isoformat() != day or
                              date.fromisoformat(day) > checked or day < previous)) or
                    (not day and len(r["refs"]) > 1)):
                raise ValueError("発表日順・出典の確認 " + r["id"])
            previous = day
            links.append(ref["url"])
        cancelled = "解約" in r["refs"][-1]["action"]
        if cancelled != (r["stage"] == "合意解約") or (cancelled and len(r["refs"]) < 2):
            raise ValueError("解約の前後の資料 " + r["id"])
        r.update(date=previous, url=r["refs"][-1]["url"], section=sectors[r["sector"]]["name"])
        if r.get("product"):
            item = catalog[r["product"]]
            if item["company"] != a:
                raise ValueError("製品と企業の組合せ " + r["id"])
            r["product_name"] = item["name"]
            item.setdefault("deals", []).append({"id":r["id"], "title":r["title"]})
        if r.get("further") and not re.fullmatch(r"(?:[a-z0-9-]+/)+(?:#[a-z0-9_-]+)?", r["further"][1]):
            raise ValueError("関連記事 " + r["id"])
        r["parties"] = []
        for key, other, role in zip((a, b), (b, a), ROLES[r["relation"]]):
            name = labels[key]
            r["parties"].append(dict(id=key, name=name, profile=key in firms, role=role))
            case = dict(id=r["id"], title=r["title"], stage=r["stage"], role=role, partner=labels[other])
            partners[key].append(case)
            if key in firms:
                firms[key].setdefault("deals", []).append(case)
        r["search"] = " ".join([
            r["title"], r["note"], r["relation"], r["section"], r["stage"], r.get("product_name",""),
            *(p["name"]+" "+p["role"] for p in r["parties"]),
            *(firms.get(k,{}).get("name_en","") for k in (a,b)),
            *(v["org"]+" "+v["action"]+" "+v["date"] for v in r["refs"]),
        ])
        sectors[r["sector"]].setdefault("deals", []).append(r)
    if set(affiliates) - set(partners):
        raise ValueError("現地法人の案件を確認してください")
    if set(others) - set(partners):
        raise ValueError("未使用の取引・協業先")
    research.validate(rows, src["checked"])
    rows.sort(key=lambda r:r["date"], reverse=True)
    counts = Counter(r["stage"] for r in rows)
    fields = Counter(r["section"] for r in rows)
    kinds = Counter(r["relation"] for r in rows)
    participants = sorted([dict(id=k, name=labels[k], records=items, profile=k in firms,
                                 english=firms.get(k, {}).get("name_en", ""))
                           for k,items in partners.items()], key=lambda c:(-len(c["records"]),c["name"]))
    title = "宇宙企業の取引と協業"
    desc = (f"{len(partners)}社・{len(rows)}件の公表例から、どの会社が誰に何を提供したかを調べられます。"
            "契約後の製造・試験・運用や解約の続報を、案件ごとにまとめました。")
    dataset = statistics_index.schema(title, desc, PATH+"#method", [("取引と協業の公表例",FILE)],
        list(dict.fromkeys(links)), ["分野","当事者と役割","仕事の内容","公表された段階","発表日","資料"])
    return dict(path=PATH, key="deals", title=title, description=desc, checked=src["checked"],
                image=research.cover(articles,"jaxa-contract-timing"), rows=rows,
                meta="宇宙企業の取引先・納入事例｜製造、輸送、販売の相手と契約後の動き｜UCHU",
                firms=participants, fields=fields.most_common(), kinds=kinds.most_common(),
                sector_ids=[(k,s["name"]) for k,s in sectors.items() if s["name"] in fields],
                references=len(set(links)), headers=columns_for(rows),
                stages=[(k,counts[k]) for k in STAGES if counts[k]], file=FILE, datasets=[dataset])


def index(page, add):
    add("取引と協業", page["title"], PATH, page["description"],
        "宇宙企業 取引先 顧客 発注先 納入先 受注 供給先 サプライチェーン 企業間取引 部品 調達 販売代理店 民間契約")
    for p in page["firms"]:
        add("取引と協業", p["name"]+"の取引・協業例", PATH+"#by-"+p["id"],
            "相手先・担当した仕事・両社の役割 "+str(len(p["records"]))+"件",
            "取引先 顧客 発注先 納入先 受注 供給先 仕入先 協力会社 " + p["english"])
    for r in page["rows"]:
        a, b = r["parties"]
        add("取引と協業", r["title"], PATH+"#"+r["id"],
            a["name"]+"・"+b["name"]+" ／ "+r["stage"], r["search"])


def columns_for(rows):
    width = max(len(r["refs"]) for r in rows)
    columns = ["分野","案件","関係","公表された段階","企業1","役割1","企業2","役割2","内容・注意点"]
    for i in range(1,width+1):
        columns.extend([f"公表日{i}",f"発表元{i}",f"発表内容{i}",f"出典{i}"])
    return columns + ["資料確認日","UCHU"]


def write(page):
    columns = page["headers"]
    target = config.DIST_DIR / FILE
    target.parent.mkdir(exist_ok=True,parents=True)
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for r in page["rows"]:
            row = [r["section"],r["title"],r["relation"],r["stage"]]
            for p in r["parties"]:
                row.extend([p["name"],p["role"]])
            row.append(r["note"])
            for x in r["refs"]:
                row.extend([x["date"], x["org"], x["action"], x["url"]])
            row.extend([""] * (len(columns)-len(row)-2))
            writer.writerow([*row, page["checked"],config.SITE_BASE_URL+"/"+PATH+"#"+r["id"]])
