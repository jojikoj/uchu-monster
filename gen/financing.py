"""会社が発表した日を基準にし、同一ラウンド、融資枠、上場を区別する。"""
from collections import Counter, defaultdict
import csv
from datetime import date
import re
from urllib.parse import urlsplit

from . import config, industry, research, statistics_index

PATH = "industry/financing/"
FILE = PATH + "financing.csv"
LISTINGS = PATH + "listings.csv"
FLAGS = {"part":"途中の発表","prior":"過去の発表を含む","ceiling":"融資枠を含む"}


def prepare(firms, sectors, articles, startups, sales):
    doc = industry.read("company_funding")
    rows = doc["rows"]
    listings = doc["listings"]
    research.validate(rows, doc["checked"])
    if len(set(r["url"] for r in rows))!=len(rows):
        raise ValueError("発表を重複して登録しています")
    index = defaultdict(list)
    profiles = {r["id"]:r for r in startups["rows"]}
    for r in sorted(rows, key=lambda x:x["date"], reverse=True):
        if (date.fromisoformat(r["date"]).year!=doc["year"]
                or not all(r[k] for k in ("method","parties","stage","purpose","note"))
                or not re.fullmatch(r"(非公表|(?:約|最大)?\d+(?:\.\d+)?億円超?)", r["amount"])):
            raise ValueError("資金調達の対象年・金額・資料 " + r["id"])
        r["section"] = sectors[r["sector"]]["name"]
        r["flag"] = FLAGS[r["aggregate"]] if "aggregate" in r else ""
        r["month"] = r["date"][:7]
        r["quarter"] = 1+(int(r["date"][5:7])-1)//3
        r["unknown"] = r["amount"]=="非公表"
        if "firm" in r:
            firm = firms[r["firm"]]
            if firm["name"]!=r["title"]:
                raise ValueError("掲載名と発表の名義 " + r["id"])
            if "startup" in firm:
                r["startup"] = firm["startup"]
            firm.setdefault("financing",[]).append((r["date"],r["stage"],r["id"]))
        if "startup" in r:
            profiles[r["startup"]].setdefault("financing",[]).append((r["date"],r["id"]))
        r["search"] = " ".join([r[k] for k in ("title","section","stage","method","amount","date","purpose",
                            "parties","note","flag")])
        index[r["title"]].append(r)
    for r in rows:
        r["related"] = [(x["id"], x["date"], x["stage"]) for x in index[r["title"]] if x!=r]
    reports = {r["firm"]:r for r in sales["rows"] if not r["segment"]}
    if {x["firm"] for x in listings}!=reports.keys() or len(listings)!=len(reports):
        raise ValueError("上場の記録と連結決算の掲載企業")
    for r in listings:
        r["id"]="listing-"+r["firm"]
        report = reports[r["firm"]]
        if not (r["context"] and r["title"] in report["title"] and r["date"]<=report["end"]
                and urlsplit(r["outline"]).hostname in ("www2.jpx.co.jp","www.jpx.co.jp")
                and re.fullmatch("[0-9A-Z]{4}",r["code"])):
            raise ValueError("上場資料と企業・決算期 " + r["id"])
        r["sales"] = report["id"]
        report["listing"] = r["id"]
    research.validate(listings, doc["checked"])
    year=doc["year"]
    title="宇宙スタートアップの資金調達と上場"
    desc=(f"{year}年に国内{len(index)}社が発表した資金調達{len(rows)}件を整理。出資と融資、融資枠や以前の発表を含む総額を区別し、"
          "企業別の発表と引受先、上場企業の公表資料を確認できます。")
    datasets=[
        statistics_index.schema(f"{year}年の宇宙スタートアップの資金調達発表",desc,
            PATH+"#list",[("資金調達の発表",FILE)],[r["url"] for r in rows],
            ["公表日","企業","調達の方法","金額（公表の範囲）","引受先・貸し手"]),
        statistics_index.schema("宇宙企業の上場時の発表","東京証券取引所グロース市場に上場した連結決算掲載企業の上場日と当日の公表資料。",
            PATH+"#listings",[("上場時の発表",LISTINGS)],[r[k] for r in listings for k in ("url","outline")],
            ["上場日・公表日","会社名","証券コード"])]
    return dict(key="financing",path=PATH,title=title,meta=f"{year}年の{title}｜出資・融資と引受先｜UCHU",
                description=desc,rows=sorted(rows,key=lambda r:r["date"],reverse=True),
                checked=doc["checked"],year=year,image=articles["space-startup-approach"]["img"],
                methods=Counter(r["method"] for r in rows).most_common(),
                fields=Counter(r["section"] for r in rows).most_common(),
                firms=len(index),undisclosed=sum(r["unknown"] for r in rows),
                previous=sum(r.get("aggregate")=="prior" for r in rows),
                listings=listings,file=FILE,list_file=LISTINGS,datasets=datasets)


def write(page):
    base = config.SITE_BASE_URL + "/" + PATH + "#"
    with (config.DIST_DIR / FILE).open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(["公表日","会社名","分野","段階","調達の方法","公表額（合計不可）","金額の範囲",
                      "引受先・貸し手の例","事業・使途","内訳・補足","発表","資料確認日","UCHU"])
        for r in page["rows"]:
            out.writerow([r[k] for k in ("date","title","section","stage","method","amount","flag","parties",
                                         "purpose","note","url")]+[page["checked"],base+r["id"]])
    with (config.DIST_DIR / LISTINGS).open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(["上場日・公表日","会社名","証券コード","市場","事業・補足","当日の公表資料","事前の資料","資料確認日","UCHU"])
        for r in page["listings"]:
            out.writerow([r["date"],r["title"],r["code"],"東証グロース",r["context"],r["url"],r["outline"],
                          page["checked"],base+r["id"]])


def index(page, add):
    add("資金調達",page["title"],PATH,page["description"],
        f"宇宙企業 出資 融資 銀行 {page['year']}年 直近 最近の動き 動向 国内 日本 上場 IPO まとめ 調達額 投資家 引受先 発表 一覧")
    add("資金調達","上場した宇宙企業の発表と決算",PATH+"#listings","東証グロース上場時の資料",
        "新規上場 IPO いつ 宇宙スタートアップ 東証 証券コード " + " ".join(
            t["title"]+" "+t["code"] for t in page["listings"]))
    for r in page["rows"]:
        add("資金調達",r["title"]+"の資金調達　"+r["stage"],PATH+"#"+r["id"],
            r["date"]+" ・ "+r["amount"]+" ・ "+r["method"],f"宇宙企業 {page['year']}年 資金 調達 "+("出資 投資家 " if r["method"]!="融資" else "貸し手 ") + r["search"])
