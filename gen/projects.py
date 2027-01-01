"""内閣府とJAXAの発注を事業名で照合。公表金額の合算や資金のひも付けはしない。"""
from __future__ import annotations

import csv
import re
from datetime import date

from . import cabinet, config, industry, research, statistics_index

PATH = cabinet.PROJECTS
FILE = PATH+"qzss.csv"
HEADERS = ["契約日", "公表年度", "件名の共通部分", "対象業務", "発注者", "契約先", "備考の変更契約表記",
           "原表の記載金額（円）", "原表番号", "PDFページ", "出典", "資料確認日", "UCHU"]
QZSS = "準天頂衛星システム11機体制（第一期）"
AGENCIES = {"qps":"QPS研究所","synspective":"Synspective"}
# 会社年表と事業のページを往復するための名義。原表の法人名と会社IDの対応。
PARTIES = {"日本電気株式会社":"nec", "三菱電機株式会社":"mitsubishi-electric", "宇宙技術開発株式会社":"sed"}


def jobs(contracts, checked):
    seen, ledger = set(), []
    for job in contracts["jobs"]:
        uid = job["id"]
        if uid in seen or not re.fullmatch(r"[a-z-]+", uid) or not job["events"]:
            raise ValueError("みちびきの契約ID " + uid)
        seen.add(uid)
        previous = ""
        for i, line in enumerate(job["events"]):
            key = line["year"], line["no"]
            day = date.fromisoformat(line["date"])
            if (key in seen or line["date"] < previous or line["date"] > checked
                    or day.year - (day.month < 4) != line["year"]
                    or line["change"] is not (i>0) or not isinstance(line["amount"],int)
                    or min(line["page"],line["no"]) < 1):
                raise ValueError("みちびきの契約行 " + str(key))
            previous = line["date"]
            seen.add(key)
            line["url"] = contracts["publications"][str(line["year"])]+"#page="+str(line["page"])
            line["status"] = "変更契約" if line["change"] else "変更の記載なし"
            ledger.append(dict(line, title=job["title"], party=job["party"], parent=uid))
    return sorted(ledger, key=lambda r:(r["date"], r["no"]))


def sar_by_year(coa):
    # 件名の対象年度。前年度末の調達が含まれるため、契約日の年度とは分離する。
    grouped = {}
    for r in coa:
        if r.get("topic")!="sar":
            continue
        when = re.search(r"令和([0-9]+)年度", r["title"])
        if not when or r["firm"] not in AGENCIES:
            raise ValueError("SARの年度と名義 " + r["id"])
        period = 2018 + int(when[1])
        part = r["title"].split(cabinet.SAR)[-1].strip("() ").replace("要件:", "")
        grouped.setdefault(period, {key:[] for key in AGENCIES})[r["firm"]].append(dict(r, part=part))
    return [(fy, {key:sorted(val, key=lambda x:x["date"]) for key,val in both.items()})
            for fy, both in sorted(grouped.items(), reverse=True)]


def drill_lines(doc, first, checked):
    """競争入札の当初契約と、同じ件名の変更契約。変更行は統計に入れず、足し引きもしない。"""
    lines, previous = [], ""
    for i, line in enumerate(doc["lines"]):
        day = date.fromisoformat(line["date"])
        if (line["date"] <= previous or line["date"] > checked or line["remark"] != ("変更契約" if i else "-")
                or not isinstance(line["amount"], int) or line["amount"] < 0 or min(line["page"], line["no"]) < 1
                or day.year - (day.month < 4) != int(first["year"])):
            raise ValueError("防災訓練の契約行 " + str(line["no"]))
        previous = line["date"]
        lines.append(dict(line, change=i > 0, url=doc["publication"] + "#page=" + str(line["page"])))
    head = lines[0]
    if len(lines) < 2 or (head["no"], head["date"], head["amount"], head["url"]) != (
            first["no"], first["date"], first["price"], first["url"]):
        raise ValueError("防災訓練の当初契約を競争入札の記録と照合してください")
    return lines


def drill_note(lines):
    changes = "と".join(f'{r["date"].replace("-", "/")}（{r["amount"]:,}円）' for r in lines if r["change"])
    return "　当初契約の金額です。同じ件名の変更契約が" + changes + "にあります。合算していません。"


def sar_bundle(doc, coa):
    """会社が1件で発表した金額と、内閣府の表で分かれる2行。税区分が不明なので金額は突き合わせない。"""
    rows = [coa.get(key) for key in doc["contracts"]]
    if (len(rows) != 2 or not all(rows) or any(r.get("topic") != "sar" or r.get("firm") != doc["firm"] for r in rows)
            or not rows[0]["date"] <= doc["date"] <= rows[1]["date"] or not doc["url"].startswith("https://")):
        raise ValueError("SARの会社発表と内閣府の契約を照合してください")
    return dict(doc, rows=rows)


def involved(contracts):
    """事業のページに契約や発表が載る会社。年表に戻り先を付ける。"""
    firms = {PARTIES[j["party"]]:("qzss","みちびきの開発契約") for j in contracts["jobs"] if j["party"] in PARTIES}
    firms.update({key:("sar","小型SAR実証の年度別比較") for key in AGENCIES})
    firms["sds"] = ("charter","日本版災害チャータの契約と出資")
    return firms


def prepare(hub, articles):
    doc = industry.read("industry_projects")
    rows = hub["cabinet"]["rows"]
    by_id = {r["id"]:r for r in rows}
    events = jobs(doc["qzss"], doc["checked"])
    amp = next(r for r in events if r["parent"]=="amplifier" and not r["change"])
    base = next(r for r in hub["routes"]["rows"] if r["no"]==832)
    if (amp["amount"], amp["date"], amp["party"], amp["url"]) != (base["price"],base["date"],base["name"],base["url"]):
        raise ValueError("JAXAの技術提案方式とみちびきの公表値を照合してください")
    drill = next(r for r in hub["history"]["rows"] if r["id"]=="contract-2024-1192")
    demo = next(r for r in hub["routes"]["rows"] if r["no"]==1445)
    capital = next(r for r in hub["financing"]["rows"] if r["id"]=="sds-20260302")
    if ({drill["company"], demo["firm"], capital["firm"], by_id["cao-8z-327"]["firm"]}!={"sds"}
            or doc["charter"]["investment"]!=capital["url"]):
        raise ValueError("衛星データサービスの社名・原表・出資発表を確認してください")
    drill_rows = drill_lines(doc["charter"]["drill"], drill, doc["checked"])
    title = "宇宙事業の発注元と受注企業"
    desc = ("みちびきの部品開発、小型SAR衛星による実証、災害時の衛星画像提供。"
            "内閣府やJAXAの契約と企業の発表から、誰が何をいくらで引き受けたのかを調べます。")
    cases = [
        dict(id="qzss", title="みちびき11機体制の開発はどの会社が担う？",
             terms="準天頂衛星システム 11機体制 第一期 みちびき QZSS 内閣府 JAXA NEC 日本電気 三菱電機 受注 契約金額 変更契約 衛星バス 測位"),
        dict(id="sar", title="内閣府の小型SAR実証をQPS研究所とSynspectiveで比較",
             terms="小型SAR衛星 コンステレーション 高分解能 広域 シンスペクティブ 受注 落札 契約金額 比較"),
        dict(id="charter", title="日本版災害チャータの契約先と衛星データサービスへの出資",
             terms="衛星画像 防災 被災状況 SOBO-WEB 災害チャーター 衛星データサービス株式会社 衛星データサービス企画 "
                   "防災訓練 防災ドリル 変更契約 旧社名 法人番号 資本増強 内閣府 JAXA 受注 契約金額")]
    data = statistics_index.schema("みちびき11機体制の開発に関するJAXAの契約",
        "同じ件名の記録を会社別に収録。備考に変更契約とある行の記載額は合算しません。",
        PATH+"#qzss",[("みちびき11機体制の開発契約", FILE)], list(doc["qzss"]["publications"].values()),
        ["契約日","原表の記載金額","変更契約の表記","契約先"])
    return dict(path=PATH, key="projects", checked=doc["checked"], title=title, description=desc, rows=cases,
                image=research.cover(articles,"satellite-image-archive"), meta="みちびきの開発と小型SAR実証の契約｜発注元と受注企業｜UCHU",
                qzss=doc["qzss"], sar=doc["sar"], years=sar_by_year(rows), coa=by_id, parties=AGENCIES,
                bundle=sar_bundle(doc["sar"]["bundle"], by_id),
                drill_lines=drill_rows, timeline_notes={drill["id"]:dict(
                    text=drill_note(drill_rows), url=drill_rows[1]["url"], label="変更契約の原表", checked=doc["checked"])},
                main=by_id["cao-6z-422"], drill=drill, demo=demo, sds=by_id["cao-8z-327"], charter=doc["charter"], events=events,
                changes=sum(r["change"] for r in events), datasets=[data], file=FILE, by_firm=involved(doc["qzss"]))


def index(page, add):
    for r in page["rows"]:
        add("発注と受注",r["title"],PATH+"#"+r["id"],page["title"],r["terms"])
    for job in page["qzss"]["jobs"]:
        add("発注と受注",job["title"],PATH+"#"+job["id"],job["party"]+" ／ みちびきの開発契約",
            "過去の契約 JAXA 契約金額 企業名 変更契約 みちびき "+QZSS)


def write(page):
    path = config.DIST_DIR / FILE
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        for r in page["events"]:
            writer.writerow([r["date"], r["year"], QZSS, r["title"], "JAXA", r["party"], r["status"],
                             r["amount"], r["no"], r["page"], r["url"], page["checked"],
                             config.SITE_BASE_URL+"/"+PATH+"#"+r["parent"]])
