"""産業マップのファイル一覧と、出典つきの集計値。公開の集計と利用者の端末で作るCSVを分ける。"""
from __future__ import annotations

import csv
from collections import defaultdict

from . import config, contract_stats, fiscal, fund_periods, market, opportunities

TOPICS = "industry/fund/themes.csv"
HOLDERS = "industry/fund/organizations.csv"
SALES = "industry/sales/sales.csv"
BASE = config.SITE_BASE_URL + "/"


def schema(name, description, path, files, references, measures, coverage=None):
    """リンク先の画面・資料の範囲だけ記載。公表日・確認日を更新日として用いない。"""
    out = {"@context": "https://schema.org", "@type": "Dataset", "name": name,
           "description": description, "url": BASE + path, "inLanguage": "ja", "isAccessibleForFree": True,
           "creator": {"@type":"Organization", "name":"UCHU編集部", "url":BASE+"about/"},
           "publisher": {"@type":"Organization", "name":config.COMPANY_NAME, "url":config.COMPANY_URL},
           "variableMeasured": measures, "isBasedOn": references,
           "distribution": [{"@type":"DataDownload", "name":label, "encodingFormat":"text/csv",
                             "contentUrl":BASE+file} for label,file in files]}
    if coverage:
        out["temporalCoverage"] = coverage
    return out


def aggregate(fund, calls):
    """代表機関は資料上の表記を残し、選択肢と同じ単位で集計する。"""
    by_topic, by_holder = defaultdict(list), defaultdict(list)
    for row in fund["rows"]:
        by_topic[row["call"]].append(row)
        by_holder[row["who"]].append(row)
    topics = []
    for key, c in calls.items():
        rows = by_topic[key]
        n = c["adopted_count"]
        if len(rows) != (n or 0):
            raise ValueError("テーマ別の採択件数 " + key)
        state = "採択あり" if rows else "採択なし" if n == 0 else "公表待ち"
        topics.append(dict(**c, key=key, count=n, status=state, holders=len({r["who"] for r in rows})
                           if n is not None else None, target="call-"+key if n else ""))
    holders = []
    for key, name in fund["names"]:
        rows = by_holder[key]
        first = min(int(r["id"][5:]) for r in rows)
        firms = {r.get("company") for r in rows if r.get("company")}
        if not rows or len(firms)>1:
            raise ValueError("代表機関の集約 " + key)
        company = next(iter(firms), "")
        holders.append(dict(key=key, name=name, count=len(rows), firm=company, target="holder-"+str(first),
                            years=[sum(r["period"]==p for r in rows) for p in fund["periods"]],
                            fields=[sum(r["field"]==f for r in rows) for f in fund["fields"]],
                            first=min(r["date"] for r in rows), last=max(r["date"] for r in rows),
                            names=list(dict.fromkeys(r["org"] for r in rows))))
    if any(sum(v[k])!=v["count"] for v in holders for k in ("years","fields")):
        raise ValueError("代表機関別の内訳")
    if len(holders) != len(by_holder) or sum(t["count"] or 0 for t in topics)!=sum(v["count"] for v in holders):
        raise ValueError("代表機関別の件数")
    fund.update(topics=topics, holders=holders, sheets=[TOPICS,HOLDERS],
                repeated=sorted((v for v in holders if v["count"]>1),key=lambda v:(-v["count"], v["name"])))


def write_fund(fund):
    fund_periods.write(fund)
    out = config.DIST_DIR / TOPICS
    out.parent.mkdir(parents=True, exist_ok=True)
    url = BASE + fund["path"]
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["期","分野","募集区分","公募テーマ","結果の状況","採択課題数","代表機関の名義数","結果公表予定（原資料）",
                    "JAXAの公募テーマ","確認日","採択課題（UCHU）"])
        for t in fund["topics"]:
            w.writerow([t["label"],t["field"],t["call_type"],t["name"],t["status"],t["count"],t["holders"],
                        t.get("result_expected",""),t["url"],fund["checked"],url+"#"+t["target"] if t["target"] else ""])
    with (config.DIST_DIR / HOLDERS).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["代表機関（名義）","課題の合計", *fund["periods"], *fund["fields"],"最初の採択公表","最新の採択公表",
                    "資料上の表記","JAXAの採択事業","確認日","課題と出典（UCHU）","企業情報（UCHU）"])
        for v in fund["holders"]:
            w.writerow([v["name"],v["count"],*v["years"],*v["fields"],v["first"],v["last"]," ／ ".join(v["names"]),
                        "https://fund.jaxa.jp/jigyou/",fund["checked"],url+"#"+v["target"],
                        BASE+"kigyo/#"+v["firm"] if v["firm"] else ""])


def contract_schemas(stats):
    work = stats["work"]["spans"]
    full = [stats["years"][str(y)]["url"] for y in range(2022,2026)]
    return [
        schema("JAXAの物品・役務の競争入札 月別の通年集計",
               "JAXAの公表表（様式3-3）から2022〜2025年度の4月〜翌3月を集計。変更・単価・0円以下を除外し、契約月ごとの契約金額の中央値と行数を掲載。",
               contract_stats.PATH+"#full-years", [("通年4年度の月別集計",fiscal.FILE)], full,
               ["契約行数","契約金額の中央値（円）","原件名に製作を含む行数"], "2022-04-01/2026-03-31"),
        schema("JAXAの契約金額と契約日 仕事内容別の比較",
               "物品・役務の競争入札をUCHU編集部が18区分に整理。各年度の通年と、2026年を含む各年4月1日〜10月30日の同一期間を別集計。両ファイルの数値には重複があります。",
               contract_stats.PATH+"#work", [(v["label"],v["file"]) for v in work.values()],
               [v["url"] for v in stats["years"].values()],
               ["契約行数","契約金額の中央値（円）","4月1日付の割合（％）","1,000万円未満の割合（％）"])
    ]


def prepare(hub, stats, needs):
    budget, sales, fund = hub["budget"], hub["sales"], hub["fund"]
    src = budget["summary"]
    budget["datasets"] = [
        schema("2027年度の宇宙関係予算 概算要求等の府省別内訳",
               "内閣府の資料から事項要求分を除く要求額と投資枠、基金関係執行予定額などを府省別に整理。政府案・成立額とは異なります。",
               budget["path"]+"#ministries", [("府省別の概算要求等",budget["file"])],
               [src["request"]], ["概算要求等（億円）","投資枠（億円）","事項要求の有無"]),
        schema("宇宙関係予算の当初予算案等と前年度補正の推移",
               "内閣府公表資料に記載の2022〜2026年度の当初予算案等、前年度補正、別掲の基金関係額。原表の丸めと集計の差を保持。",
               budget["path"]+"#history", [("宇宙関係予算の推移",budget["archive"])],
               [r["url"] for r in src["history"]], ["当初予算案等（億円）","前年度補正（億円）","基金関係執行予定額の別掲（億円）"])
    ]
    sales["datasets"] = [
        schema("宇宙企業の決算 売上・営業損益と受注残",sales["description"],sales["path"]+"#compare",
               [("通期決算と補足指標",SALES)],sorted({v for r in sales["rows"] for v in (r["url"],r["op_url"],r["backlog_url"],
                   *(x[1] for x in r.get("followup",{}).get("refs",[])))}),
               ["会計期間","売上・事業収益（千円または百万円）","別掲項目","営業損益","受注残高"])]
    fund["datasets"] = [
        schema("宇宙戦略基金の公募テーマ別・代表機関別の採択件数",
               "JAXAが発表した第一期から第三期の採択を集計。再公募などは別テーマとして数え、結果の公表前と採択なしを区別。配分額や契約件数を表すものではありません。",
               fund["path"]+"#distribution",[("公募テーマ別",TOPICS),("代表機関別",HOLDERS)],
               ["https://fund.jaxa.jp/jigyou/","https://fund.jaxa.jp/kobo/"],
               ["採択課題数","代表機関の名義数","分野","期"])]
    fund["datasets"].append(schema("宇宙戦略基金の採択課題と実施機関が示した予定",
        "第一期と第二期のPRシート集で照合した開始・終了の予定。紹介がない課題は採択結果と掲載状況だけを記載。",
        fund["path"]+"#periods",[("採択結果と実施予定",fund_periods.FILE)],
        fund["schedule"]["sources"] + ["https://fund.jaxa.jp/jigyou/"],
        ["代表機関","採択結果の公表日","開始予定","終了予定","資料の版"]))
    write_fund(fund)
    work = stats["work"]["spans"]
    # 一覧に掲載する数値は、CSV生成時の集計から取る。単位と重複の有無を読者が選べるようにする。
    hub["downloads"] = [
        ("市場・企業・予算", [
            ("都道府県別の企業・試験・契約", "地域ごとの取り組みと出典、掲載拠点、契約先の住所を集計。契約は2022〜2025年度の通年と2026年10月30日まで。",hub["regions"]["file"],hub["regions"]["path"]+"#method",len(hub["regions"]["rows"])),
            ("国内の宇宙機器売上", "2015〜2024年度。2023年度は調査なし。金額は百万円。",market.SHEET,market.PATH+"#market",len(hub["facts"]["years"])),
            ("スタートアップと公表資料", "法人番号と本店所在地、基金の代表機関、競争入札の同名の契約先を掲載。",hub["startups"]["file"],hub["startups"]["path"]+"#method",len(hub["startups"]["rows"])),
            ("宇宙企業の通期決算", "連結5社と宇宙事業1社。売上・補助金・営業損益、期末と通期後の受注残を区別。",SALES,sales["path"]+"#compare",len(sales["rows"])),
            ("府省別の概算要求", "2027年度の要求と前年度欄。金額のない事項要求は別記。",budget["file"],budget["path"]+"#ministries",len(src["agencies"])),
            ("当初予算案等の推移", "2022〜2026年度。当初案・補正・基金の集計範囲は注記を参照。",budget["archive"],budget["path"]+"#history",len(src["history"]))]),
        ("技術開発・商談", [
            ("基金の採択と実施予定", "採択時の名義、結果公表日、実施期間の予定とPRシートのページ。未確認の期間は空欄。",
             fund_periods.FILE,fund["path"]+"#periods",len(fund["rows"])),
            ("基金の公募テーマ", "再公募・追加公募を区別。結果が未公表なら件数は空欄。",TOPICS,fund["path"]+"#distribution",len(fund["topics"])),
            ("基金の代表機関", "期別・分野別の採択課題数と、各機関の課題を開くリンク。",HOLDERS,fund["path"]+"#distribution",len(fund["holders"])),
            ("公開ニーズの工程と条件", "16工程を全6分野と宇宙関連4分野に分けて集計。複数の条件に重複あり。",needs["cross_csv"],needs["path"]+"#requirements",len(needs["cross"])*len(needs["tags"])),
            ("企業の公開ニーズ", "北海道と長野の商談資料。技術ごとの条件と相談経路。",opportunities.CSV_FILE,needs["path"]+"#method",len(needs["rows"]))]),
        ("JAXAの物品・役務の随意契約表", [
            ("企画競争・技術提案方式など", "各年4月1日〜10月30日。3区分の件数・中央値と除外条件。原表行数と除外数は同じ年で共通。",hub["routes"]["file"],hub["routes"]["path"]+"#method",hub["routes"]["counted"])]),
        ("JAXAの物品・役務の競争入札", [
            ("契約先別の年度集計", "表記を照合した契約先の行数と中央値。2026年度は10月30日まで。",hub["vendors"]["file"],hub["vendors"]["path"]+"#method",hub["vendors"]["count"]),
            ("通年の月別集計", "2022〜2025年度の4月〜翌3月。1〜3月は翌年。",fiscal.FILE,contract_stats.PATH+"#full-years",48),
            ("通年の仕事別集計", "同じ4年度。18区分の金額・行数と4月1日付の割合。",work["fiscal"]["file"],contract_stats.PATH+"#work",work["fiscal"]["length"]),
            ("同じ期間の仕事別集計", "2022〜2026年の各4月1日〜10月30日を18区分で比較。",work["common"]["file"],contract_stats.PATH+"#work",work["common"]["length"]),
            *((f["title"]+"（5年比較）","各年4月1日〜10月30日の範囲で、中央値・金額帯・評価方式を集計。",f["url"],contract_stats.PATH+"#download",f["rows"]) for f in stats["files"])])
    ]
    if "financing" in hub:
        info = hub["financing"]
        hub["downloads"].insert(1,("資金調達と上場",[
            ("国内の資金調達", "同じラウンドや融資枠の重複に注意。引受先・内訳と公表資料。",info["file"],info["path"]+"#list",len(info["rows"])),
            ("資金調達企業の年表", "企業ごとの調達発表、基金の採択課題、競争入札の契約日と原資料。",
             info["compare"]["file"],info["path"]+"#compare",len(info["compare"]["events"])),
            ("上場時の公表資料", "連結決算を掲載した会社の上場日・証券コードと発表資料。",info["list_file"],info["path"]+"#listings",len(info["listings"]))]))
    if "projects" in hub:
        cases = hub["projects"]
        hub["downloads"].insert(1,("内閣府の事業とJAXAの契約", [
            ("みちびき11機体制の開発契約", "JAXAの契約表の記載額と変更契約の区別。合算しないでください。",
             cases["file"],cases["path"]+"#qzss",len(cases["events"]))]))
    if "cabinet" in hub:
        coa = hub["cabinet"]
        hub["downloads"].insert(1,("内閣府の契約", [
            ("内閣府の宇宙関連契約", "契約日と年度、分野、契約金額、入札方法または随意契約の理由。単価契約の金額は空欄。",
             coa["file"],coa["path"]+"#method",len(coa["rows"]))]))
    if "fleet" in hub:
        fleet = hub["fleet"]
        hub["downloads"].insert(1,("地球観測衛星", [
            ("国内企業の衛星の打ち上げ・運用状況", "QPS-SAR、StriX、GRUSを1機1行。会社ごとに基準日と公表機数の定義が異なります。",
             fleet["file"],fleet["path"]+"#method",len(fleet["rows"]))]))
    if "sbir" in hub:
        grants = hub["sbir"]
        hub["downloads"].insert(1,("実証補助金", [
            ("宇宙分野のSBIR採択・審査履歴", "企業別の上限、追加配分と改定額。実際の交付額とは異なります。",
             grants["file"],grants["path"]+"#method",len(grants["events"]))]))
    if "deals" in hub:
        deals = hub["deals"]
        hub["downloads"].insert(1,("企業間の取引と協業", [
            ("取引・協業の事例", "両社の役割、発表ごとの経緯と契約後の続報。資料が複数ある場合も1案件1行。",
             deals["file"],deals["path"]+"#method",len(deals["rows"]))]))
    if "timeline" in hub:
        log = hub["timeline"]
        hub["downloads"].insert(1,("企業ごとの動き", [
            ("宇宙企業の事業年表", "採択、契約、資金調達と決算など。企業別の記録で、関係する2社の年表に載る取引があります。",
             log["file"],log["path"]+"#method",log["total"])]))
    if "japan_results" in hub:
        results = hub["japan_results"]
        hub["downloads"].append(("国内ロケットの実績", [
            ("打ち上げ日と成否", "衛星・探査機を打ち上げた号機、実施機関、射場、結果と出典。",
             results["file"],results["path"]+"#method",len(results["rows"]))]))
    if "jobs" in hub:
        roles = hub["jobs"]
        hub["downloads"].append(("職種と採用情報", [
            ("宇宙産業の職種例", "仕事内容、必要な経験、歓迎条件と各社の公式資料。確認日時点の掲載例です。",
             roles["file"],roles["path"]+"#method",len(roles["rows"]))]))
    if "answers" in hub:
        if "parts" in hub["answers"]:
            z = hub["answers"]["parts"]["qualified"]
            hub["downloads"].append(("部品の認定と調達", [
                (z["title"], "品種、メーカー名、認定の有効期限ごとの掲載行数。",z["file"],z["path"],z["count"])]))
        hub["downloads"].append(("仕事の疑問と出典", [
            (p["label"], p["title"]+"。資料別の要点と参照先。",p["file"],p["path"]+"#sources",
             sum(r["refs"] for r in p["rows"])) for p in hub["answers"].values()]))
