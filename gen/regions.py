"""原表の契約相手の住所、企業情報の拠点、試験場所、地域事例を区別して結ぶ。"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import date
from statistics import median

from . import config, industry, research, statistics_index

PATH = "industry/regions/"
FILE = PATH + "prefectures.csv"
OMIT = {"withheld":"名義の表示を省略", "group":"複数社の名義",
        "abroad":"海外の住所", "blank":"国内の都道府県の記載なし"}
STORY_TYPES = ("相談・連携", "公募・採択", "実証・利用", "ものづくり")
COLORS = {"orders":(1,10,50,200), "firms":(1,3,5,10), "labs":(1,2,3,5), "case":(1,2,3,4)}
MODES = {"orders":("JAXA契約","行","競争入札の契約相手の住所です。現場や納入先の所在地は分かりません。"),
         "firms":("企業","社","企業一覧の所在地に載せた本社などを集計。所在地欄に複数の都道府県がある場合はそれぞれで数え、ほかの工場や事業所は含めません。"),
         "labs":("試験設備","件","振動と熱真空の試験を、実施場所を確認できた設備・サービス別に集計。相談窓口の所在地だけのものは含みません。"),
         "case":("衛星活用","件","利用・実証の場所が分かる衛星データや衛星通信などの事例です。提供企業の所在地とは異なります。")}


def addresses(history):
    source = industry.read("contract_regions")
    if set(source)!=set(industry.PREFS)|set(OMIT):
        raise ValueError("地域名と集計対象外の区分")
    groups = defaultdict(list)
    seen = set()
    for place,periods in source.items():
        for year,numbers in periods.items():
            for n in numbers:
                key = year+"-"+str(n)
                row = history["by_id"].get(key)
                if not row or key in seen or bool(row["party"])==(place=="withheld"):
                    raise ValueError("契約先の地域・原表番号 " + key)
                seen.add(key)
                row["area"] = place if place not in OMIT else ""
                groups[place].append(row)
    if seen != set(history["by_id"]):
        raise ValueError("地域の分類がない契約")
    return groups


def amounts(rows):
    values = [r["price"] for r in rows]
    return dict(n=len(rows), median=median(values) if values else None, low=sum(v<10000000 for v in values),
                names=len({r["vendor_id"] for r in rows}))


def prepare(companies, testing, hub):
    source, stories = industry.read("regions"), industry.read("regional_projects")
    rows = source["regions"]
    history = hub["history"]
    contracts = addresses(history)
    cases = {v["id"]:v for v in hub["cases"]["rows"]}
    if ([r["name"] for r in rows]!=industry.PREFS or set(stories)!=set(industry.PREFS)
            or len({(r["x"],r["y"]) for r in rows})!=len(rows)):
        raise ValueError("地域の掲載順・配置")
    if any(r.get("municipality") for r in rows if r.get("selected") not in (2018,2020,2023)):
        raise ValueError("推進自治体の選定年")
    facilities = defaultdict(list)
    for key,lab in testing.items():
        for x in lab["rows"]:
            if x["pref"] in industry.PREFS and "窓口" not in x["area"]:
                facilities[x["pref"]].append(dict(name=x["org"], title=x["model"], kind=lab["subject"],
                                area=x["area"], rate="rates" in x, url=lab["path"]+"#lab-"+x["id"]))
    counts = Counter()
    unique = set()
    for r in rows:
        name,slug = r["name"],r["id"]
        r["short"] = name if name=="北海道" else name[:-1]
        r["region"] = industry.REGIONS[name].split()[0]
        r["firms"] = [dict(id=c["id"], name=c["name"], area=c["office"]["area"], label=c["office"]["label"])
                      for c in companies if name in c["prefectures"]]
        r["labs"] = facilities[name]
        r["examples"] = [cases[v] for v in r.get("cases", [])]
        r["themes"] = [x for x in hub["fund"]["rows"] if x["id"] in r.get("fund", [])]
        if len(r["themes"])!=len(r.get("fund",[])):
            raise ValueError("地域に関連する基金課題 " + name)
        for x in r["themes"]:
            x.setdefault("local_projects",[]).append((name,slug))
        group = contracts[name]
        r["all"] = amounts(group)
        r["full"] = amounts([x for x in group if x["year"]!="2026"])
        r["recent"] = amounts([x for x in group if x["year"]=="2026"])
        r["counts"] = dict(orders=len(group),firms=len(r["firms"]),labs=len(r["labs"]),case=len(r["examples"]))
        r["tones"] = {k:sum(n>=cut for cut in COLORS[k]) for k,n in r["counts"].items()}
        counts.update(r["counts"])
        unique.update(x["vendor_id"] for x in group)
        r["rated"] = sum(x["rate"] for x in r["labs"])
        r["work"] = Counter(x["kind"] for x in group).most_common(3)
        r["sample"] = (max((x for x in group if x["kind"]==r["work"][0][0]),
                          key=lambda x:(x["date"],x["no"])) if group else None)
        r["jump"] = "area-"+slug
        r["story"] = stories[name]
        r["title"] = name+"の宇宙産業"
        r["url"] = source["snet"]
        search = [name,r["short"],industry.REGIONS[name],r.get("municipality",""),
                  " ".join(f["name"] for f in r["firms"]), " ".join(l["name"] for l in r["labs"])]
        if r["story"]:
            story = r["story"]
            r["url"] = story["url"]
            if (not story["url"].startswith("https://") or story["type"] not in STORY_TYPES or not all(story[k].strip() for k in ("title","org","fact","question"))
                    or (story.get("date") and date.fromisoformat(story["date"])>date.fromisoformat(source["checked"]))):
                raise ValueError("地域の取組 " + name)
            search.extend([story[k] for k in ("title","org","type","fact")])
        if r.get("selected"):
            search.append("S-NET 宇宙ビジネス創出推進自治体")
        r["search"] = " ".join(search)
    research.validate(rows,source["checked"])
    excluded = [(label,len(contracts[key])) for key,label in OMIT.items()]
    unknown = sum(v for _,v in excluded)
    if counts["orders"]+unknown!=len(history["rows"]):
        raise ValueError("地域の契約合計")
    by_code = {r["name"]:r for r in rows}
    history["areas"] = [(r["name"],r["id"],r["all"]["n"]) for r in rows if r["all"]["n"]]
    history["unplaced"] = unknown
    for c in companies:
        c["locations"] = [(v,by_code[v]["id"]) for v in c["prefectures"]]
    for lab in testing.values():
        for x in lab["rows"]:
            if x["pref"] in by_code and "窓口" not in x["area"]:
                x["pref_path"] = PATH+"#"+by_code[x["pref"]]["id"]
    mode_counts = {k:sum(bool(r["counts"][k]) for r in rows) for k in MODES}
    title="都道府県別の宇宙産業"
    desc=(f'47都道府県ごとに宇宙関連の開発や支援策を1件ずつ公表資料とともに紹介。企業の拠点、試験設備や衛星の活用事例を探せます。'
          f'JAXAの物品・役務の競争入札{counts["orders"]:,}行を契約先の所在地で集計し、仕事と金額を比較できます。')
    dataset = statistics_index.schema("JAXAの契約先と宇宙関連企業・試験設備の都道府県別集計",
            "原表の契約先住所で物品・役務の競争入札を集計。2022〜2025年度の通年と2026年度4月1日〜10月30日を区別。企業・試験情報は当サイトの掲載分。",PATH+"#method",
            [("都道府県別の掲載件数と契約金額",FILE)], [p["url"] for p in industry.read("contract_periods").values()]+
            [source["snet"],statistics_index.BASE+"kigyo/",statistics_index.BASE+"kigyo/test/"] + [r["story"]["url"] for r in rows],
            ["契約行数","契約金額の中央値（円）","契約先名義数","掲載企業数","掲載設備・サービス数","地域の取組","発表元"])
    return dict(key="regions", path=PATH, title=title, rows=rows, file=FILE, datasets=[dataset],
                description=desc, meta=title+"｜地域の企業・試験設備とJAXAの契約先｜UCHU",
                checked=source["checked"], image=source["photo"], snet=source["snet"],
                excluded=excluded, unknown=unknown, parties=len(unique), count=len(history["rows"]),
                mapped=counts["orders"], totals=counts, firms=len(companies), modes=MODES, mode_counts=mode_counts,
                projects={k:[r for r in rows if r["story"] and r["story"]["type"]==k] for k in STORY_TYPES},
                distribution=COLORS, selected=sum(bool(r.get("selected")) for r in rows),
                rated=sum(r["rated"] for r in rows), multi=sum(r["all"]["names"] for r in rows)-len(unique))


def write(page):
    with (config.DIST_DIR / FILE).open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.writer(f)
        cols = ["都道府県","掲載企業（拠点のある会社）","試験設備・サービス","うち料金の試算に対応","利用・実証の事例"]
        for span in ("全対象","2022〜2025年度通年","2026年4月1日〜10月30日"):
            cols.extend([span+"・契約行数",span+"・契約先名義",span+"・中央値（円）",span+"・1,000万円未満の行数"])
        w.writerow(cols+["S-NET選定の自治体","選定年度","地域の取組","発表元","地域の情報源","種類","公表日等（記載分）","概要","相談前の質問","地域別の内訳","契約明細","出典と集計条件"])
        for r in page["rows"]:
            numbers = [r[k][field] for k in ("all","full","recent") for field in ("n","names","median","low")]
            project = r.get("story") or {}
            w.writerow([r["name"],len(r["firms"]),len(r["labs"]),r["rated"],len(r["examples"]),*numbers,
                        r.get("municipality",""),r.get("selected",""),project.get("title",""),project.get("org",""),
                        project.get("url",""),project.get("type",""),project.get("date",""),project.get("fact",""),
                        project.get("question",""),statistics_index.BASE+PATH+"#"+r["id"],
                        statistics_index.BASE+"nyusatsu/contracts/#"+r["jump"] if r["all"]["n"] else "",
                        statistics_index.BASE+PATH+"#method"])
