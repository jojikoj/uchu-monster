"""企業を起点に、掲載済みの異なる種類の資料を日付ごとにたどる。"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import date
from urllib.parse import urlparse

from . import config, research, statistics_index

PATH = "industry/timeline/"
FILE = PATH + "timeline.csv"
KINDS = {
    "fund": ("基金採択", "結果公表"),
    "history": ("競争入札", "契約"),
    "routes": ("企画・技術提案", "契約"),
    "cabinet": ("内閣府の契約", "契約"),
    "financing": ("資金調達", "発表"),
    "deals": ("取引・協業", "発表"),
    "sales": ("通期決算", "決算発表"),
    "updates": ("企業の動き", "発表"),
}
# 同じ出来事を取引例とニュースで扱う場合だけ、個別に確認して1行にまとめる。
# 資料URLが同じでも別の案件（同一の契約一覧や複数代理店）はまとめない。
SAME_EVENT = {
    "jsat-penguin-1-inspection": "penguin",
    "pale-blue-axelspace-termination": "al-lab-pbh",
    "ispace-bridgestone-rover-tire": "ultra-tire",
}
MERGER = "https://www.skyperfectjsat.space/jp/news/20260401"
COLUMNS = ["年表の企業", "日付", "日付の意味", "種類", "関係する会社・名義", "内容", "金額の意味",
           "公表金額・単位", "注意点と経過", "出典", "詳しく読む", "関連資料", "参考ページ", "資料確認日", "年表"]


def collect(hub, firms):
    logs = defaultdict(list)
    seen = set()
    notes = hub.get("projects", {}).get("timeline_notes", {})

    def add(kind, source, firm, name, title, detail, metric="", amount="", ref=None, seq=0):
        if not firm:
            return
        if firm not in firms:
            raise ValueError("企業年表にないID " + firm)
        key = source["id"]
        label, meaning = KINDS[kind]
        day = ref["date"] if ref else source["published" if kind == "sales" else "date"]
        url = (ref or source)["url"]
        link = hub[kind]["path"] + "#" + key
        stamp = hub[kind]["checked"]
        extra_url = extra_link = extra_label = ""
        if kind == "fund" and source["plan"].get("stop"):
            plan = source["plan"]
            detail += "　実施予定 " + plan["start"] + "〜" + plan["stop"] + "（" + plan["version"] + "の資料）。"
            extra_url = plan["url"]
        if firm == "skyperfect-jsat" and day and day < "2026-04-01":
            detail += "　2026年4月1日の合併前の旧法人の案件です。"
            extra_url = MERGER
        note = notes.get(key) if kind == "history" else None
        if note:
            stamp = max(stamp, note["checked"])
            detail += note["text"]
            extra_url, extra_label = note["url"], note["label"]
        uid = firm + "-" + key + ("-s" + str(seq) if seq else "")
        if (uid in seen or not name or not title or (day and date.fromisoformat(day) > date.fromisoformat(stamp))
                or not url.startswith("https://") or not urlparse(url).hostname or bool(metric) != bool(amount)):
            raise ValueError("年表の名義・内容・金額・出典 " + uid)
        seen.add(uid)
        logs[firm].append(dict(
            id=uid, key=key, kind=kind, label=label, day=day, meaning=meaning if day else "発表日不明",
            name=name, title=title, metric=metric, amount=amount, detail=detail, url=url, link=link,
            extra_url=extra_url, extra_link=extra_link, extra_label=extra_label, checked=stamp))

    for r in hub["fund"]["rows"]:
        text = "代表機関として採択。交付額や受注の確定を示すものではありません。"
        if r.get("other_date"):
            text += "　課題の個別ページでは" + r["other_date"].replace("-", "/") + "と記載されています。"
        add("fund", r, r.get("company"), r["org"], r["title"], text)
    for r in hub["history"]["rows"]:
        terms = ["JAXA・物品と役務", r["method"], r["scope"], "複数年度" if r["multi"] else ""]
        add("history", r, r.get("company"), r["party"], r["title"], " ／ ".join(filter(None, terms)),
            "契約金額", f'{r["price"]:,}円')
    for r in hub["routes"]["rows"]:
        detail = "JAXA・" + r["label"] + " ／ " + r["category"]
        add("routes", r, r["firm"], r["name"], r["title"], detail,
            "契約金額", f'{r["price"]:,}円')
    for r in hub.get("cabinet", {}).get("rows", []):
        detail = " ／ ".join([r["kind"], r["basis"], r["section"]])
        if r.get("note") and r.get("firm")!="skyperfect-jsat":
            detail += "　"+r["note"]
        add("cabinet", r, r.get("firm"), r["party"], r["title"], detail,
            "契約金額" if r["amount"] is not None else "金額記載なし", r["text"])
    for r in hub["financing"]["rows"]:
        note = "　".join(filter(None, [r["flag"], r["note"]]))
        add("financing", r, r.get("firm"), r["title"], r["stage"], note, r["method"], r["amount"])
    for r in hub["sales"]["rows"]:
        scope = ("持株会社の" if r["group"] else "") + r["scope"]
        period = r["start"].replace("-", "/") + "〜" + r["end"].replace("-", "/")
        add("sales", r, r["firm"], r["title"], period + "の決算", scope + "。 " + r["note"],
            r["label"], f'{r["value"]:,}' + r["unit"])
    for r in hub["deals"]["rows"]:
        a, b = r["parties"]
        for party, partner in ((a, b), (b, a)):
            if not party["profile"]:
                continue
            firm = party["id"]
            name = party["name"] + "（" + party["role"] + "）と " + partner["name"] + "（" + partner["role"] + "）"
            for i, ref in enumerate(r["refs"], 1):
                note = ref["org"] + "　" + ref["action"]
                if i == len(r["refs"]):
                    note += "　" + r["note"]
                elif r["stage"] == "合意解約":
                    note += "　" + r["date"].replace("-", "/") + "に合意解約を発表。"
                add("deals", r, firm, name, r["title"], note, ref=ref, seq=i)
    for r in hub["updates"]["rows"]:
        firm = r["company"]
        if r["id"] in SAME_EVENT:
            events = [e for e in logs[firm] if e["kind"] == "deals" and
                      e["key"] == SAME_EVENT[r["id"]] and e["day"] == r["date"]]
            if len(events) != 1 or events[0]["extra_link"]:
                raise ValueError("同じ出来事の名義と発表日を再確認 " + r["id"])
            event = events[0]
            event["extra_link"] = hub["updates"]["path"] + "#" + r["id"]
            if r["url"] != event["url"]:
                event["extra_url"] = r["url"]
            continue
        name = r["org"]
        if r.get("cooperation"):
            name = r["cooperation"]["parties"] + "（発表元は" + r["org"] + "）"
        if r["id"] == "astroscale-adras-j-reentry":
            name = "株式会社アストロスケール（国内事業会社）"
        add("updates", r, firm, name, r["title"], r["fact"])
    return logs


def prepare(hub, firms, articles):
    rows, totals = [], Counter()
    sources, merged = set(), 0
    for firm, events in collect(hub, firms).items():
        counts = Counter(e["kind"] for e in events)
        if len(counts) < 2:
            continue
        events.sort(key=lambda e:e["day"], reverse=True)
        company = firms[firm]
        company["timeline"] = len(events)
        project = hub.get("projects", {}).get("by_firm", {}).get(firm)
        title = company["name"] + "の事業年表"
        key = "firm-" + firm
        years = sorted({e["day"][:4] for e in events if e["day"]}, reverse=True)
        for e in events:
            sources.add(e["url"])
            if e["extra_url"]:
                sources.add(e["extra_url"])
            if e["extra_link"]:
                merged += 1
        totals.update(counts)
        rows.append(dict(id=key, title=title, firm=firm, name=company["name"], english=company["name_en"],
                         what=company["what"], areas=company["fields"], registry=company.get("registry"),
                         needs=company.get("needs"), project=project, products=bool(company.get("catalog")), years=years,
                         counts=counts, events=events, latest=events[0]["day"], unknown=sum(not e["day"] for e in events)))
    # 紹介例以外の掲載順は名前順。行数や金額を企業の評価に使わない。
    rows.sort(key=lambda x:x["name"].casefold())
    company_ids = {r["firm"] for r in rows}
    examples = [("arkedge", "アークエッジ・スペース", "月の測位をめぐる2つの契約"),
                ("pale-blue", "Pale Blue", "実証の契約から合意解約まで"),
                ("solafune", "Solafune", "基金、融資枠を含む調達、受注")]
    focus = {"arkedge": ("compare-lans", "LANS"), "pale-blue": ("pbh-100", "PBH-100")}
    if not all(key in company_ids and firms[key]["name"] == name for key,name,_ in examples):
        raise ValueError("年表の会社を再確認")
    total = sum(totals.values())
    undated = sum(r["unknown"] for r in rows)
    title = "宇宙企業の事業年表"
    desc = (f"{len(rows)}社の基金採択、JAXAや内閣府との契約、企業同士の取引、資金調達や決算を会社別にまとめました。"
            "契約日と発表日を区別して、原資料に戻れます。")
    stats = statistics_index.schema(title, desc, PATH+"#method", [(title, FILE)], sorted(sources),
                                    ["企業","日付","日付の意味","種類","関係する会社・名義","公表金額の意味","資料確認日"])
    return dict(title=title, meta=title+"｜基金採択・受注・資金調達・取引を会社別に追う｜UCHU",
                description=desc, path=PATH, key="timeline", file=FILE, rows=rows,
                image=research.cover(articles,"jaxa-contract-timing"), kinds=KINDS, examples=examples, focus=focus,
                total=total, undated=undated, merged=merged, columns=COLUMNS, totals=totals,
                merger=MERGER, datasets=[stats], checked=max(e["checked"] for r in rows for e in r["events"]))


def index(page, add):
    add("企業年表", page["title"], PATH, page["description"],
        "企業別 年表 時系列 案件履歴 会社 企業研究 比較 契約 受注 取引 企業分析 調査")
    for record in page["rows"]:
        kinds = "・".join(KINDS[k][0] for k in KINDS if k in record["counts"])
        add("企業年表", record["title"], PATH+"#"+record["id"], kinds,
            record["english"]+" 時系列 企業調査 会社の動き 年表 契約履歴 案件履歴 企業研究")


def write(page):
    target = config.DIST_DIR / FILE
    target.parent.mkdir(exist_ok=True, parents=True)
    base = config.SITE_BASE_URL + "/"
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for r in page["rows"]:
            for e in r["events"]:
                writer.writerow([
                    r["name"], e["day"], e["meaning"], e["label"], e["name"], e["title"],
                    e["metric"], e["amount"], e["detail"], e["url"], base + e["link"],
                    e["extra_url"], base + e["extra_link"] if e["extra_link"] else "", e["checked"],
                    base + PATH + "#" + e["id"]])
