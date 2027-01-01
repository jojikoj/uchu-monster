"""様式3-4の理由欄で区分した企画競争・技術提案方式。様式3-3の契約行とは別に扱う。"""
from __future__ import annotations

from collections import Counter
import csv
from datetime import date
from statistics import median

from . import config, industry, research, statistics_index

PATH = "nyusatsu/routes/"
FILE = PATH + "selection.csv"
TOPICS = {"地球観測・衛星データ","衛星・通信・測位","宇宙輸送・ロケット","月・惑星の探査",
          "有人活動・宇宙実験","宇宙科学・天文","航空","部品・試験・基礎技術","広報・映像・会議","運営・調査・人材"}
METHODS = {"plan": "企画競争", "tech": "技術提案方式", "other": "ほかの理由"}
POLICY = "https://stage.tksc.jaxa.jp/compe/file/policy2.pdf#page=3"
RULE = "https://stage.tksc.jaxa.jp/compe/file/policy3.pdf#page=4"
MERGER = "https://www.skyperfectjsat.space/jp/news/20260401"
EXAMPLES = {
    103: "原表にある法人番号は7010401072259です。吸収合併と社名変更があった日付の契約なので、現在の同名会社と分けて掲載しています。",
    213: "原表の英語の件名は途中までです。観測に組み合わせる機器や開発の対象は特定していません。",
    350: "併記された英文の末尾が途中までのため、日本語の件名を基にしています。",
    484: "原表の英語の件名は途中で切れています。温度以外に何を考慮するかは分かりません。",
    571: "原表は末尾の略称が途中までのため、観測機器と対象を基にまとめました。",
    325: "原表には同じ件名で別の日付・相手方の契約があります。2行を同じ業務の単価としては扱えません。",
    695: "原表の件名にあるのは中継番組の制作と運営です。打ち上げ自体にかかる費用はこの金額からは分かりません。",
    1132: "原表の法人番号欄に数字13桁の記載がないため、企業一覧への照合には使っていません。",
    1840: "中継番組を制作・運営するほか、業務記録の撮影も含みます。",
    1927: "同じ年度の長期滞在ミッションの広報には、別の契約先の記載もあります。原表だけでは担当範囲の違いは分かりません。"
}
UPDATED = "2026-12-10"


def figures(rows):
    if not rows:
        raise ValueError("提案による契約の集計対象がありません")
    return dict(n=len(rows), median=median(r["price"] for r in rows),
                low=sum(r["price"] < 10_000_000 for r in rows),
                first=sum(r["date"][5:] == "04-01" for r in rows))


def check_years(periods):
    if [p["year"] for p in periods] != list(range(2022,2027)):
        raise ValueError("様式3-4の比較年度")
    for p in periods:
        n = 0
        for key in METHODS:
            group = p[key]
            n += group["n"]
            if (not group["n"] or group["median"] <= 0
                    or not all(0 <= group[m] <= group["n"] for m in ("first", "low"))):
                raise ValueError("理由別の集計値 " + str(p["year"]))
        removed = [p[k] for k in ("change", "unit", "zero", "negative")]
        if (min(removed)<0 or n+sum(removed)!=p["raw"]
                or p["url"]!=f'https://stage.tksc.jaxa.jp/compe/zui/nendo/zui{p["year"]}nendo.pdf'):
            raise ValueError("様式3-4の対象範囲 " + str(p["year"]))
        p["n"] = n
        comparisons = p["comparisons"]
        if [sum(comparisons[key]["excluded"][j] for key in METHODS) for j in range(4)] != removed:
            raise ValueError("選定方法別の除外数")
        for key, details in comparisons.items():
            if not (0 < details["through_sep"] <= p[key]["n"] and details["sep_median"] > 0
                    and 0 <= details["under_two"] <= p[key]["low"] and details["over_three"] > 0
                    and details["floor_median"] >= 3000000
                    and details["over_three"] + details["under_two"] <= p[key]["n"]):
                raise ValueError("9月までの件数・300万円以上の集計 " + key)


def prepare(players, articles):
    doc = industry.read("contract_routes")
    periods, rows = doc["periods"], doc["rows"]
    check_years(periods)
    latest = periods[-1]
    known = {v:k for k,v in industry.read("company_registry")["numbers"].items()}
    index = {}
    related = Counter()
    for row in rows:
        no = row["no"]
        day = date.fromisoformat(row["date"])
        if (not 1 <= no <= latest["raw"] or no in index
                or not date(latest["year"],4,1) <= day <= date(latest["year"],10,30)
                or not latest["from_page"] <= row["page"] <= latest["to_page"]
                or row["method"] not in ("plan","tech") or row["price"] <= 0 or not row["name"]
                or row["category"] not in TOPICS or not row["keywords"].strip()
                or (row["number"] and (len(row["number"])!=13 or not row["number"].isdigit()))):
            raise ValueError("提案による契約の明細 " + str(no))
        label = METHODS[row["method"]]
        firm = known.get(row["number"], "") if no != 103 else ""
        if firm:
            related[firm] += 1
        row.update(id="proposal-"+str(no), label=label, firm=firm,
                   company="株式会社" in row["name"], note=EXAMPLES.get(no),
                   url=latest["url"]+"#page="+str(row["page"]))
        keys = [row["name"], label, str(row["price"]), row["date"], "No."+str(no),
                row["category"], row["keywords"], "RFP" if row["method"]=="tech" else ""]
        if firm:
            keys.append(players[firm]["name"])
        row["search"] = " ".join(keys)
        index[no] = row
    research.validate(rows, doc["checked"])
    years = {p["year"]:p for p in periods}
    for a,row in index.items():
        row["previous"] = []
        for b in row.get("related", []):
            if a==b or a not in index[b]["related"]:
                raise ValueError("関連する契約 " + str(a))
        for year,no,pn,amount in row.get("prior", []):
            source = years[year]
            if (row["method"]!="tech" or year >= latest["year"]
                    or not source["from_page"] <= pn <= source["to_page"] or min(no,amount)<=0):
                raise ValueError("過年度の技術提案方式 " + str(a))
            row["previous"].append(dict(year=year,no=no,amount=amount,url=source["url"]+"#page="+str(pn)))
    for key,n in related.items():
        players[key]["route_count"] = n
    rows.sort(key=lambda r:(r["date"],r["no"]),reverse=True)
    plan = [r for r in rows if r["method"]=="plan"]
    tech = [r for r in rows if r["method"]=="tech"]
    if figures(plan)!=latest["plan"] or figures(tech)!=latest["tech"]:
        raise ValueError("企画競争・技術提案方式の集計と明細が一致しません")
    companies = figures([r for r in plan if r["company"]])
    desc=(f'JAXAの物品・役務の随意契約表から、変更・単価契約・0円以下を除き、2026年4月1日〜10月30日の企画競争{len(plan)}件、'
          f'技術提案方式{len(tech)}件を選定理由で抽出。契約先・仕事内容・金額を検索し、5年分の同時期を比較できます。')
    dataset = statistics_index.schema("JAXAの物品・役務の随意契約表に載る選定理由の比較",
            "各年4月1日〜10月30日の様式3-4を、企画競争、技術提案方式、ほかの理由に分けて集計。変更・単価契約と0円以下の行を除外。除外数などの共通列は理由ごとに同じ値を繰り返します。",
            PATH+"#method", [("理由別の5年比較",FILE)], [p["url"] for p in periods],
            ["契約行数","契約金額の中央値（円）","1,000万円未満の行数","4月1日付の行数"])
    return dict(key="routes", path=PATH, title="JAXAの企画競争と技術提案方式", rows=rows,
                meta="JAXAの企画競争・技術提案方式｜契約先と金額を調べる｜UCHU",
                description=desc, checked=doc["checked"], image=articles["jem-sfcb-review"]["img"],
                prior_count=sum(bool(r["previous"]) for r in tech), updated=UPDATED,
                all_stats=figures(rows), index=index, periods=periods, latest=latest, labels=METHODS, companies=companies,
                categories=Counter(r["category"] for r in rows).most_common(),
                firms=sorted([(k,players[k]["name"],n) for k,n in related.items()],key=lambda v:v[1]),
                advisory=MERGER, policy=POLICY, rule=RULE, datasets=[dataset], file=FILE,
                counted=len(METHODS)*len(periods), video=[index[695],index[1840]])


def write(page):
    with (config.DIST_DIR / FILE).open("w",encoding="utf-8-sig",newline="") as f:
        out = csv.writer(f)
        out.writerow(["期間の始め","期間の終わり","選定理由の区分","対象行数","契約金額の中央値（円）",
                      "1,000万円未満の行数","4月1日付の行数","以下は同じ年の全区分に共通・原表行数",
                      "変更の除外","次に単価の除外","次に0円の除外","次に負額の除外","同じ年の9月末までの対象行数","9月末までの中央値（円）",
                      "200万円未満の行数","300万円以上の行数","300万円以上の中央値（円）",
                      "区分別の変更","区分別の単価","区分別の0円","区分別の負額","備考","JAXAの原表","集計方法","確認日"])
        for p in page["periods"]:
            for key,label in METHODS.items():
                x = p[key]
                v = p["comparisons"][key]
                notice = "速報（原表更新 "+UPDATED+"）／少額随意契約の基準変更後" if p==page["latest"] else ""
                out.writerow([str(p["year"])+"-04-01",str(p["year"])+"-10-30",label,
                              x["n"],x["median"],x["low"],x["first"],p["raw"],p["change"],p["unit"],
                              p["zero"],p["negative"],v["through_sep"],v["sep_median"],v["under_two"],
                              v["over_three"],v["floor_median"],*v["excluded"],notice,p["url"]+"#page="+str(p["from_page"]),
                              statistics_index.BASE+PATH+"#method",page["checked"]])
