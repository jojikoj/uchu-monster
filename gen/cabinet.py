"""内閣府の物品・役務に載った宇宙関連の契約。単価契約、契約年度、事業名を分ける。"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from datetime import date
from urllib.parse import urlsplit

from . import config, industry, research, statistics_index

PATH = "nyusatsu/cabinet/"
FILE = PATH + "cabinet.csv"
HEADERS = ["契約日", "契約年度", "公表区分", "方式・随意契約の理由（要約）", "件名", "分野", "相手方（原表）",
           "検索用の名称", "契約金額（円）", "金額の記載", "注記", "原表番号", "PDFページ", "資料の基準日",
           "内閣府の原表", "補足資料", "資料確認日", "UCHU"]
SAR = "小型SAR衛星コンステレーションの利用拡大に向けた実証"
PROJECTS = "industry/projects/"


def ledger(doc):
    stamp = date.fromisoformat(doc["checked"])
    seen = set()
    rows = []
    for code, s in doc["sources"].items():
        if (s["kind"] not in ("競争入札", "随意契約") or date.fromisoformat(s["listed"]) > stamp
                or not all(urlsplit(s[t]).netloc=="www.cao.go.jp" and s[t].startswith("https://") for t in ("pdf","csv"))):
            raise ValueError("内閣府・原表 " + code)
    for r in doc["rows"]:
        s = doc["sources"][r["source"]]
        stamp_date = date.fromisoformat(r["date"])
        fy = stamp_date.year - (stamp_date.month < 4)
        num = r["no"]
        uid = f'cao-{r["source"]}-{num}'
        if uid in seen or not 1 <= num <= s["total"] or r["page"] < 1 or s["fy"] != fy or r["date"] > s["listed"]:
            raise ValueError("契約年度・行・日付 " + uid)
        if not all(r[t] for t in ("title","label","party","basis")):
            raise ValueError("公表欄 " + uid)
        value = r["amount"]
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError("契約金額 " + uid)
        if r.get("ref") and not r["ref"][1].startswith("https://"):
            raise ValueError("補足資料 " + uid)
        if r.get("firm") == "skyperfect-jsat" and r["date"] >= "2026-04-01":
            raise ValueError("合併当日の旧法人番号を現法人に集約しない " + uid)
        seen.add(uid)
        r = dict(r, id=uid, year=fy, kind=s["kind"], issued=s["listed"], section=doc["fields"][r["field"]],
                 url=s["pdf"]+"#page="+str(r["page"]), link=config.SITE_BASE_URL + "/" + PATH + "#" + uid,
                 text=f"{value:,}円" if value is not None else "単価契約", mode="金額あり" if value is not None else "単価契約")
        routes = []
        if SAR in r["title"]:
            routes.append(("実証の年度別比較", PROJECTS+"#sar"))
            r["topic"] = "sar"
        if "準天頂" in r["title"] and "11機" in r["title"]:
            routes.append(("みちびきの開発契約", PROJECTS+"#qzss"))
            r["topic"] = "qzss"
        if r["id"] == "cao-8z-327":
            routes.append(("災害時の画像提供と出資", PROJECTS+"#charter"))
        if r["field"]=="position" and "災害・危機管理" in r["title"]:
            r["topic"] = "dcr"
        r["routes"] = routes
        words = [r["label"], r["party"], r["section"], r["date"], r["basis"], r["kind"], r.get("note","")]
        if r["field"]=="position":
            words.extend(["みちびき", "QZSS", "衛星測位"])
        if r.get("topic") == "dcr":
            words.extend(["災危通報", "DC Report"])
        if r.get("topic") == "sar":
            words.extend(["小型SAR衛星", "合成開口レーダー"])
        if r["label"]=="Synspective":
            words.append("シンスペクティブ")
        words.append(str(value) if value is not None else r["mode"])
        r["keywords"] = " ".join(words)
        rows.append(r)
    return sorted(rows, key=lambda x:x["date"], reverse=True)


def prepare(firms, articles):
    doc = industry.read("cabinet")
    rows = ledger(doc)
    counts, years, fields, kinds = Counter(), Counter(), Counter(), Counter()
    linked = defaultdict(list)
    for r in rows:
        counts[r["label"]] += 1
        fields[r["field"]] += 1
        years[r["year"]] += 1
        kinds[r["kind"]] += 1
        if r.get("firm"):
            linked[r["firm"]].append(r)
    for key, items in linked.items():
        if len({r["label"] for r in items}) != 1:
            raise ValueError("内閣府の契約先 " + key)
        firms[key]["cabinet"] = len(items)
    # JSの契約先の絞り込みは掲載名で行う。JSなしの絞り込みも同じ名称の行をまとめる。
    buyers = {items[0]["label"]:key for key,items in linked.items()}
    for r in rows:
        r["buyer"] = buyers.get(r["label"], "")
    title = "内閣府の宇宙関連契約"
    desc = (f"衛星画像の購入から、みちびきの開発、宇宙産業の調査まで。"
            f"2023年度以降に内閣府が公表した物品・役務の契約から{len(rows)}件を選び、契約先と金額を原表で確認できます。")
    tables = dict(sorted(doc["sources"].items(), key=lambda item:-item[1]["fy"]))
    data = statistics_index.schema(title, desc, PATH+"#method", [("契約と出典の一覧", FILE)],
        [t["pdf"] for t in tables.values()], ["契約年度", "契約額", "契約先", "公表区分", "契約日"])
    return dict(path=PATH, key="cabinet", title=title, description=desc, checked=doc["checked"],
                image=research.cover(articles, "satellite-interface-standard"), rows=rows, tables=tables,
                meta="内閣府の宇宙関連契約｜衛星画像やみちびきの発注先と契約金額｜UCHU",
                total=sum(t["total"] for t in tables.values()), units=sum(r["amount"] is None for r in rows),
                fields=[(k, doc["fields"][k], n) for k,n in fields.most_common()],
                sources=doc["overview"], headers=HEADERS, file=FILE, datasets=[data],
                years=sorted(years.items(), reverse=True), kinds=kinds.most_common(), parties=counts.most_common(),
                by_firm={k:items[0]["label"] for k,items in linked.items()},
                series=Counter(r.get("topic","") for r in rows))


def index(page, add):
    add("内閣府の契約", page["title"], PATH, page["description"],
        "内閣府 調達 契約額 金額 宇宙 衛星 測位 入札実績 契約先 一覧 どこ いくら 随意契約 落札 政府 官公庁")
    for f, section, n in page["fields"]:
        add("内閣府の契約", section+"の契約", PATH+"#field-"+f, f'内閣府の公表資料から{n}件。', "内閣府 契約先 受注 金額 調達")
    for r in page["rows"]:
        detail = f'{r["label"]} ／ {r["date"]}契約 ／ {r["text"]}'
        add("内閣府の契約", r["title"], PATH+"#"+r["id"], detail,
            "内閣府 調達 契約金額 "+r["keywords"])


def write(page):
    path = config.DIST_DIR / FILE
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        for r in page["rows"]:
            writer.writerow([r["date"], r["year"], r["kind"], r["basis"], r["title"], r["section"], r["party"],
                             r["label"], r["amount"], r["mode"], r.get("note"), r["no"], r["page"], r["issued"],
                             r["url"], r["ref"][1] if r.get("ref") else "", page["checked"], r["link"]])
