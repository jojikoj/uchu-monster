"""国内の衛星・探査機の打ち上げを発射日で並べる。地上試験は含めない。"""
from __future__ import annotations

from collections import Counter
import csv
from datetime import date
import re

from . import config, industry, research, statistics_index


PATH = "launches/japan/results/"
FILE = PATH + "flights.csv"
SLUG = {"H3":"h3","H-IIA":"h2a","H-IIB":"h2b","イプシロン":"epsilon",
        "カイロス":"kairos","SS-520":"ss520","M-V":"mv"}
ALIAS = {"H3":"エイチスリー", "H-IIA":"H2A H-2A HⅡA", "H-IIB":"H2B H-2B HⅡB",
         "カイロス":"KAIROS", "イプシロン":"epsilon", "M-V":"ミュー ミューファイブ M5", "SS-520":"SS520"}
SITES = {"H3":"種子島宇宙センター", "H-IIA":"種子島宇宙センター", "H-IIB":"種子島宇宙センター",
         "カイロス":"スペースポート紀伊", "イプシロン":"内之浦宇宙空間観測所",
         "M-V":"内之浦宇宙空間観測所", "SS-520":"内之浦宇宙空間観測所"}
AGENCIES = {"JAXA":"宇宙航空研究開発機構","三菱重工業":"MHI","宇宙開発事業団":"NASDA",
            "宇宙科学研究所":"ISAS","スペースワン":"Space One"}


def provider(kind, unit):
    if kind == "H-IIA":
        if unit<=5:
            return "宇宙開発事業団"
        return "三菱重工業" if unit>=13 else "JAXA"
    if kind == "H-IIB" and unit>=4:
        return "三菱重工業"
    if kind == "M-V" and unit==5:
        return "宇宙科学研究所"
    if kind=="カイロス":
        return "スペースワン"
    return "JAXA"


def prepare(history, photos):
    d = industry.read("japan_results")
    refs = d["references"]
    start, end = date.fromisoformat(d["since"]), date.fromisoformat(d["through"])
    if start>end or end>date.fromisoformat(d["checked"]):
        raise ValueError("打ち上げ集計の対象期間")
    rows = []

    def add(kind, n, day, mark, link, *, detail="", unit="", more="", payload_refs=()):
        if (type(n) is not int or n<1 or not detail or mark not in ("成功","失敗","失敗（飛行中断）")
                or not start<=date.fromisoformat(day)<=end):
            raise ValueError("打ち上げ結果の日付か分類 " + kind + day)
        if not unit:
            unit = ("試験機" if (kind=="H-IIA" and n<=2) or (kind=="H-IIB" and n==1) else "") + str(n)+"号機"
        title=kind+" "+unit
        result = "成功" if mark == "成功" else "失敗"
        site=SITES[kind]
        owner=provider(kind,n)
        note = ""
        if kind=="H-IIA" and n==2:
            note="ロケットは成功。搭載した実験機DASHの分離は失敗"
        if kind=="H3" and n in (4,5,7,8,9,10):
            note="輸送サービスは三菱重工業"
        if kind=="M-V" and n==5:
            note="当時の鹿児島宇宙空間観測所"
        if kind=="SS-520" and n==4:
            note="飛行中に第2段の点火を中止"
        if kind=="カイロス":
            note="事業者の発表は飛行中断"
        key=" ".join([title,kind+str(n)+"号機",kind+"ロケット"+unit,ALIAS[kind],day,day[:4]+"年",
                      mark,site,owner,AGENCIES[owner],detail,note,"打上げ 打ち上げ"])
        rows.append(dict(id=SLUG[kind]+"-"+str(n),kind=kind,number=n,unit=unit,title=title,date=day,
                         year=day[:4],site=site,owner=owner,note=note,result=result,detail=detail,
                         url=link,more=more,payload_refs=list(payload_refs),search=key))

    for family in ("H3","イプシロン","カイロス","H-IIA"):
        for x in history["rockets"][family]:
            n=re.search(r"(\d+)号機",x["unit"])
            if n:
                number=int(n[1])
            elif x["unit"] in ("初号機","試験機"):
                number=1
            else:
                raise ValueError("号機 " + x["unit"])
            sources=x["sources"]
            add(family,number,x["date_jst"],x["result"],sources[0],
                detail=x["payload"],unit=x["unit"].split("（最終")[0],
                more=sources[1] if len(sources)>1 else "",
                payload_refs=x.get("payload_refs",()))
    for kind,n,day,outcome,detail,*extra in d["earlier"]:
        if kind not in ("H-IIA","H-IIB") or len(extra)>1:
            raise ValueError("三菱重工の実績表 " + kind)
        add(kind,n,day,outcome,refs["mhi"],more=extra[0] if extra else "",
            detail=detail)
    for kind,n,day,outcome,detail,source in d["missions"]:
        if kind not in ("M-V","SS-520"):
            raise ValueError("科学衛星・打ち上げ実証の記録")
        add(kind,n,day,outcome,source,detail=detail,more=refs["ss4"] if kind=="SS-520" and n==4 else "")
    research.validate(rows,d["checked"])
    if Counter(r["kind"] for r in rows) != d["counts"]:
        raise ValueError("機種別の打ち上げ数")
    rows.sort(key=lambda r:r["date"],reverse=True)
    launchers=[]
    for name,count in d["counts"].items():
        failures=sum(r["result"]=="失敗" and r["kind"]==name for r in rows)
        launchers.append(dict(name=name,slug=SLUG[name],total=count,success=count-failures,failures=failures))
    failures=sum(x["failures"] for x in launchers)
    years=[]
    for year in range(end.year,start.year-1,-1):
        events=[r for r in rows if r["year"]==str(year)]
        failed=sum(r["result"]=="失敗" for r in events)
        years.append(dict(year=str(year),total=len(events),success=len(events)-failed,failures=failed))
    desc=(f"{start.year}〜{end.year}年の国内3射場、{len(launchers)}機種を収録。"
          f"{len(rows)}回の打ち上げについて、日付、号機、主な搭載物、実施者、成否と公式発表を確認できます。")
    data=statistics_index.schema("国内ロケットの打ち上げ実績",desc,PATH+"#method",
         [("号機別結果と出典",FILE)],list(refs.values()),
         ["日付（日本時間）","機種","号機","主な搭載物","射場","打上げ事業者・実施機関","結果"],d["since"]+"/"+d["through"])
    image = dict(photos["tanegashima"],folder="sites",file="tanegashima.webp")
    return dict(key="japan_results",title="日本のロケット打ち上げ実績",meta=f"国内ロケットの打ち上げ結果一覧｜{start.year}〜{end.year}年の機種と成否｜UCHU",
                description=desc,rows=rows,image=image,file=FILE,path=PATH,checked=d["checked"],
                launchers=launchers,success=len(rows)-failures,failures=failures,source=refs,start=start.year,
                end=end.year,years=years,peak=max(y["total"] for y in years),sites=Counter(r["site"] for r in rows),
                agencies=Counter(r["owner"] for r in rows),datasets=[data])


def write(page):
    output=config.DIST_DIR/FILE
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["日付（日本時間）","機種","号機","主な搭載物","射場","打上げ事業者・実施機関","結果","補足",
                         "打上げ結果の出典","その他の資料","確認日","UCHU"])
        for r in page["rows"]:
            writer.writerow([r["date"],r["kind"],r["unit"],r["detail"],r["site"],r["owner"],r["result"],r["note"],
                             r["url"]," ".join(filter(None,[r["more"],*(u for _,u in r["payload_refs"])])),page["checked"],config.SITE_BASE_URL+"/"+PATH+"#"+r["id"]])


def index(page,add):
    add("打ち上げ",page["title"],PATH,page["description"],
        "国内ロケット 過去の打ち上げ 実績 成功 失敗 打上げ結果 成否 回数 推移 号機別 年別 一覧 国産 日本 国内 射場 比較 "+ " ".join(SLUG))
    for y in page["years"]:
        year = y["year"]
        sites = dict.fromkeys(r["site"] for r in page["rows"] if r["year"] == year)
        add("打ち上げ", year+"年の国内ロケット打ち上げ結果", PATH+"#year-"+year,
            f'国内3射場での実施分{y["total"]}回 ・ 予定日と実施日は異なります',
            "日本 日程 過去の予定 実績 実施日 JAXAの資料 " + " ".join(sites))
    for row in page["rows"]:
        add("打ち上げ",row["title"]+"の打ち上げ結果",PATH+"#"+row["id"],
            row["date"]+" ・ "+row["result"]+" ・ "+row["site"],
            row["search"]+f' 実績 成否 日本 国内ロケット 日程 {int(row["date"][5:7])}月')
