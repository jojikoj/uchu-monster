"""会社が発表した日を基準にし、同一ラウンド、融資枠、上場を区別する。"""
from collections import Counter, defaultdict
import csv
from datetime import date
import re
from urllib.parse import urlsplit

from . import config, industry, research, statistics_index
from .startups import normalize

PATH = "industry/financing/"
FILE = PATH + "financing.csv"
LISTINGS = PATH + "listings.csv"
TIMELINE = PATH + "milestones.csv"
FLAGS = {"part":"途中の発表","prior":"過去の発表を含む","ceiling":"融資枠を含む",
         "support":"公的支援も同時に発表"}


def compare(organizations, index, fund, history):
    """発表の会社と代表機関・契約先を同じ名義で照合。資金の出どころや契約との因果は推定しない。"""
    if organizations.keys()!=index.keys():
        raise ValueError("資金調達の企業と照合用名義が一致しません")
    grants, deals = defaultdict(list), defaultdict(list)
    for r in fund["rows"]:
        grants[normalize(r["org"])].append(r)
    for r in history["rows"]:
        if r["party"]:
            deals[normalize(r["party"])].append(r)
    public = industry.read("company_registry")["numbers"]
    used, shown, others, events = set(), [], [], []
    for title, releases in index.items():
        obj = organizations[title]
        name = normalize(obj["name"])
        if not name or name in used or "株式会社" not in name:
            raise ValueError("資金調達の名義を確認 " + title)
        used.add(name)
        projects, contracts = grants[name], deals[name]
        company = releases[0].get("firm")
        if (any(r.get("firm")!=company for r in releases) or
                any(r.get("company")!=company for r in projects+contracts)):
            raise ValueError("発表した企業のIDと名義が不一致 " + title)
        if contracts:
            if (not company or not obj.get("number") or public[company]!=obj["number"]
                    or len({x["vendor_id"] for x in contracts})!=1):
                raise ValueError("契約先と発表企業の法人番号を確認 " + title)
        elif "number" in obj:
            raise ValueError("契約の名義変更を確認 " + title)
        chain = []
        for r in releases:
            chain.append(dict(date=r["date"], label="資金調達", item=r["stage"]+"　"+r["method"],
                amount=r["amount"], note=r["note"], path=PATH+"#"+r["id"], source=r["url"],
                more=r.get("more","")))
        for r in projects:
            chain.append(dict(date=r["date"], label="基金採択", item=r["title"], amount="",
                note="代表機関として採択。交付額や入金額は示していません。",
                path="industry/fund/#"+r["id"], source=r["url"], more=r["pdf"]))
        for r in contracts:
            chain.append(dict(date=r["date"], label="競争入札", item=r["title"],
                amount=f'{r["price"]:,}円', note=f'{r["year"]}年度 No.{r["no"]} 契約額。売上の計上時期や計上額は示していません。',
                path="nyusatsu/contracts/#"+r["id"], source=r["url"], more=""))
        chain.sort(key=lambda r:(r["date"],r["path"]))
        events.extend((title,obj["name"],e) for e in chain)
        if not projects and not contracts:
            others.append(dict(title=title, id=releases[0]["id"]))
            continue
        key="track-"+releases[-1]["id"].rsplit("-",1)[0]
        for r in projects+contracts+releases:
            r["track"]=key
        shown.append(dict(id=key, name=obj["name"], title=title, firm=company, timeline=chain,
                          issues=len(releases), projects=len(projects), contracts=len(contracts)))
    shown.sort(key=lambda a:(-a["contracts"], -a["projects"], normalize(a["title"])))
    if len({r["id"] for r in shown})!=len(shown):
        raise ValueError("企業別の経過に重複したIDがあります")
    return dict(rows=shown, others=others, events=events, file=TIMELINE,
        projects=sum(a["projects"] for a in shown), contracts=sum(a["contracts"] for a in shown),
        funded=sum(bool(a["projects"]) for a in shown), vendors=sum(bool(a["contracts"]) for a in shown),
        both=sum(bool(a["projects"] and a["contracts"]) for a in shown))


def write_comparison(data, checked):
    with (config.DIST_DIR / TIMELINE).open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(["会社名","照合名義","日付","種類","調達方法・課題・仕事","発表額または契約額（合計不可）",
                      "金額の扱い","資料","補足資料","資料確認日","UCHU"])
        for title,name,e in data["events"]:
            out.writerow([title,name]+[e[k] for k in ("date","label","item","amount","note","source","more")]+[
                checked,config.SITE_BASE_URL+"/"+e["path"]])


def prepare(firms, sectors, articles, startups, sales, fund, history):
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
                or not re.fullmatch(r"(非公表|(?:約|最大)?(?:\d+(?:\.\d+)?億円超?|\d{1,3}(?:,\d{3})*万円))", r["amount"])):
            raise ValueError("資金調達の対象年・金額・資料 " + r["id"])
        r["section"] = sectors[r["sector"]]["name"]
        r["flag"] = FLAGS[r["aggregate"]] if "aggregate" in r else ""
        r["month"] = r["date"][:7]
        r["quarter"] = 1+(int(r["date"][5:7])-1)//3
        r["unknown"] = r["amount"]=="非公表"
        if bool(r.get("more"))!=bool(r.get("more_label")):
            raise ValueError("補足資料の表記 " + r["id"])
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
    cross = compare(doc["organizations"],index,fund,history)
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
    title="宇宙関連企業の資金調達と上場"
    desc=(f"{year}年に国内{len(index)}社が発表した資金調達{len(rows)}件を整理。出資と融資、融資枠や以前の発表を含む総額を区別し、"
          "企業別の発表と引受先、上場企業の公表資料を確認できます。")
    datasets=[
        statistics_index.schema(f"{year}年の宇宙関連企業の資金調達発表",desc,
            PATH+"#list",[("資金調達の発表",FILE)],[r["url"] for r in rows],
            ["公表日","企業","調達の方法","金額（公表の範囲）","引受先・貸し手","宇宙以外の事業を含む例"]),
        statistics_index.schema("宇宙企業の上場時の発表","東京証券取引所グロース市場に上場した連結決算掲載企業の上場日と当日の公表資料。",
            PATH+"#listings",[("上場時の発表",LISTINGS)],[r[k] for r in listings for k in ("url","outline")],
            ["上場日・公表日","会社名","証券コード"])]
    datasets.append(statistics_index.schema("資金調達企業の発表・基金採択・競争入札の年表",
        f'{len(index)}社の発表と、宇宙戦略基金の代表機関・JAXA競争入札の契約先を照合。金額は合計できません。',
        PATH+"#compare",[("企業別の年表",TIMELINE)],list(dict.fromkeys(e["source"] for _,_,e in cross["events"])),
        ["資金調達の公表額","基金の採択課題","競争入札の契約額"]))
    return dict(key="financing",path=PATH,title=title,meta=f"{year}年の{title}｜出資・融資と引受先｜UCHU",
                description=desc,rows=sorted(rows,key=lambda r:r["date"],reverse=True),
                checked=doc["checked"],year=year,image=articles["space-startup-approach"]["img"],
                methods=Counter(r["method"] for r in rows).most_common(),
                fields=Counter(r["section"] for r in rows).most_common(),
                firms=len(index),undisclosed=sum(r["unknown"] for r in rows),
                previous=sum(r.get("aggregate")=="prior" for r in rows),
                compare=cross,listings=listings,file=FILE,list_file=LISTINGS,datasets=datasets)


def write(page):
    write_comparison(page["compare"],page["checked"])
    base = config.SITE_BASE_URL + "/" + PATH + "#"
    with (config.DIST_DIR / FILE).open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(["公表日","会社名","分野","段階","調達の方法","公表額（合計不可）","金額の範囲",
                      "引受先・貸し手の例","事業・使途","内訳・補足","発表","資料確認日","UCHU","宇宙以外の事業を含む例","補足資料"])
        for r in page["rows"]:
            out.writerow([r[k] for k in ("date","title","section","stage","method","amount","flag","parties",
                                         "purpose","note","url")]+[page["checked"],base+r["id"],
                                         "該当" if r.get("mixed") else "",r.get("more","")])
    with (config.DIST_DIR / LISTINGS).open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(["上場日・公表日","会社名","証券コード","市場","事業・補足","当日の公表資料","事前の資料","資料確認日","UCHU"])
        for r in page["listings"]:
            out.writerow([r["date"],r["title"],r["code"],"東証グロース",r["context"],r["url"],r["outline"],
                          page["checked"],base+r["id"]])


def index(page, add):
    add("資金調達",page["title"],PATH,page["description"],
        f"宇宙企業 スタートアップ ベンチャー 宇宙スタートアップ 資金調達 出資 融資 銀行 {page['year']}年 直近 最近の動き 動向 国内 日本 上場 IPO まとめ 調達額 投資家 引受先 発表 一覧")
    add("資金調達","資金調達・宇宙戦略基金の採択・JAXAとの契約を企業ごとに比較",PATH+"#compare",
        "企業別の年表とCSV","スタートアップ 受注実績 融資 出資 調達額 補助金 競争入札 比較表 照合 時系列")
    add("資金調達","上場した宇宙企業の発表と決算",PATH+"#listings","東証グロース上場時の資料",
        "新規上場 IPO いつ 宇宙スタートアップ 東証 証券コード " + " ".join(
            t["title"]+" "+t["code"] for t in page["listings"]))
    for r in page["rows"]:
        add("資金調達",r["title"]+"の資金調達　"+r["stage"],PATH+"#"+r["id"],
            r["date"]+" ・ "+r["amount"]+" ・ "+r["method"],f"宇宙企業 {page['year']}年 資金 調達 "+("出資 投資家 " if r["method"]!="融資" else "貸し手 ") + r["search"])
