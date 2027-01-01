"""公開資料の横断検索。取引関係や募集の有無は各資料の明示した範囲だけ扱う。"""
from __future__ import annotations

from collections import Counter
from datetime import date
import re
from urllib.parse import urlparse

from . import fund_periods, industry

MAP = ("宇宙産業マップ", "industry/")
BUY = ("入札・公募", "nyusatsu/")
CASES = "industry/cases/"
FUND = "industry/fund/"


def cover(articles, slug):
    """記事だけに当てはまる注記を、ほかのページの写真説明に流用しない。"""
    photo = articles[slug]["img"].copy()
    suffixes = ("今回の採択事業とは別の機体です。", "記事の比較対象とは別の機器です。",
                "本文の加工時間は試算例です。", "本文の金額・日程は説明用の例です。")
    for note in suffixes:
        photo["caption"] = photo["caption"].removesuffix(note)
    return photo


def validate(rows, checked):
    ids = set()
    for r in rows:
        if not re.fullmatch(r"[a-z0-9-]+", r["id"]) or r["id"] in ids:
            raise ValueError("資料IDの形式・重複 " + r["id"])
        ids.add(r["id"])
        for field in ("url", "more", "schedule", "pdf", "theme_url", "sheet", "rule", "supplement"):
            if r.get(field):
                parsed = urlparse(r[field])
                if parsed.scheme != "https" or not parsed.hostname:
                    raise ValueError(r["id"] + " 参照先")
        if r.get("date") and date.fromisoformat(r["date"]) > date.fromisoformat(checked):
            raise ValueError(r["id"] + " 資料日")
        if not r.get("title") or not r["url"]:
            raise ValueError(r["id"] + " 内容")


def render(site, page, parent=MAP):
    path = page["path"]
    ld = industry.collection(page["title"], path, ((x["title"], path + "#" + x["id"]) for x in page["rows"]))
    ld[0]["description"] = page["description"]
    ld.extend(page.get("datasets",[]))
    site.render(page["key"] + ".html", path, h1=page["title"], title=page["meta"], hub=page,
                description=page["description"], crumbs=[("ホーム", ""), parent, (page["title"], path)], jsonld=ld)


def cases(players, sectors, articles):
    data = industry.read("industry_cases")
    rows = data["cases"]
    validate(rows, data["checked"])
    classifications = ("実利用", "導入決定・準備", "実証・研究")
    for r in rows:
        if not r["limit"] or not r["question"] or r["mode"] not in classifications:
            raise ValueError(r["id"] + " 導入の段階・限界・問い")
        r["sector"] = sectors[r["use"]]["name"]
        r["firms"] = []
        ids = set(r.get("also", []))
        if r["company"]:
            ids.add(r["company"])
        for key in sorted(ids):
            c = players[key]
            r["firms"].append({"name": c["name"], "id": key})
            c.setdefault("cases", []).append({"title": r["title"], "id": r["id"]})
        r["search"] = " ".join([r["field"], r["user"], r["provider"], r["tech"], r["mode"],
                                "衛星データ" if r["use"] == "data" else r["sector"], r["fact"]])
        sectors[r["use"]].setdefault("cases", []).append(r)
    industries, usage = (Counter(r[k] for r in rows) for k in ("field", "mode"))
    return dict(key="cases", path=CASES, title="宇宙技術の活用事例", rows=rows,
                meta="衛星データ・衛星通信・測位の活用事例｜導入効果と実証の限界｜UCHU",
                description=f"水道の漏水調査、農地の巡回、災害対応、船舶通信、除雪車の測位、宇宙実験など{len(industries)}分野。"
                            "衛星データなどを使った企業・自治体の公表資料から、成果と導入前に確かめたい点を比較できます。",
                image=articles["satellite-image-archive"]["img"], fields=industries, usage=usage, checked=data["checked"],
                keywords="宇宙ビジネス 衛星データ 衛星画像 衛星通信 活用事例 導入事例 宇宙利用 実証実験 社会実装 地球観測")


# 編集部の選定。採択先からの発注を示すものではない。
READING = {
    "launch": ("176", "175"), "satellite": ("196", "174"), "component": ("162", "47"),
    "test": ("64", "70"), "ground": ("180", "189"), "data": ("177", "135"),
    "navigation": ("178", "59"), "orbit": ("185", "187"), "moon": ("102", "99"),
}


def fund(players, sectors, articles):
    data = industry.read("fund_projects")
    calls, rows = data["calls"], data["rows"]
    status = data["applications"]
    date.fromisoformat(status["checked"])
    if type(status["count"]) is not int or status["count"] < 0 or status["url"] != "https://fund.jaxa.jp/kobo/":
        raise ValueError("宇宙戦略基金の公募確認日・件数")
    validate(rows, data["checked"])
    fields = ("衛星等", "宇宙輸送", "探査等", "分野共通")
    periods = {1: "第一期", 2: "第二期", 3: "第三期"}
    known = Counter(r["call"] for r in rows)
    docs = set()
    pending, none = [], []
    for key, rec in calls.items():
        n = rec["adopted_count"]
        if n is None:
            if rec.get("result_expected"):
                rec["result_expected"] = re.sub(r"年0(\d)月", r"年\1月", rec["result_expected"])
            pending.append(rec)
        elif n == 0:
            none.append(rec)
        if (known[key] != (n or 0) or rec["field"] not in fields or rec["period"] not in periods
                or not rec["url"].startswith("https://fund.jaxa.jp/techlist/")):
            raise ValueError(key + " テーマと採択結果が不一致")
        rec["label"] = periods[rec["period"]]
    names = {}
    # 表示名は各資料のまま。選択肢だけは同じ大学の大学院・法人の表記を統一。
    schools = {"京都大学":"国立大学法人京都大学", "横浜国立大学":"国立大学法人横浜国立大学",
               "東京大学大学院":"国立大学法人東京大学"}
    for r in rows:
        c = calls[r["call"]]
        ref = r["url"].rstrip("/").split("/")[-1]
        if (not r["url"].startswith("https://fund.jaxa.jp/selectedcompany/") or r["id"] != "fund-" + ref[5:]
                or r["pdf"] in docs or not re.fullmatch(r"https://fund\.jaxa\.jp/content/uploads/[^/]+\.pdf#page=[1-9]\d*", r["pdf"])):
            raise ValueError(r["id"] + " 課題の出典")
        docs.add(r["pdf"])
        original = "".join(r["org"].split())
        who = schools.get(original, original)
        r.update(field=c["field"], period=c["label"], theme=c["name"], theme_url=c["url"], method=c["call_type"],
                 who=who, categories=[(k, sectors[k]["name"]) for k in r["sectors"]])
        names.setdefault(who, who if who in schools.values() else r["org"])
        if r.get("company"):
            c = players[r["company"]]
            r["firm"] = c["name"]
            r["buyer"] = bool(c.get("needs"))
            c.setdefault("projects", []).append({"id": r["id"], "title": r["title"], "org": who, "field":r["field"]})
            if c["projects"][0]["org"] != who:
                raise ValueError("同じ会社に異なる代表機関の名前 " + r["id"])
            if len(c["projects"]) == 1:
                r["anchor"] = "by-" + c["id"]
        r["search"] = " ".join([r["org"], who, r["field"], r["period"], r["words"], r["theme"], r.get("firm", ""),
                                " ".join(n for _,n in r["categories"]), "採択 宇宙戦略基金 研究開発 JAXA"])
    by_id = {r["id"]: r for r in rows}
    schedule = fund_periods.attach(rows, data["checked"])
    for key, picks in READING.items():
        examples = [by_id["fund-" + k] for k in picks]
        if not all(key in r["sectors"] for r in examples):
            raise ValueError("市場別の採択例を見直してください " + key)
        sectors[key]["projects"] = examples
    table = []
    for period in periods.values():
        counts = Counter(r["field"] for r in rows if r["period"] == period)
        table.append(dict(period=period, counts=[counts[f] for f in fields], total=sum(counts.values())))
    return dict(key="fund", title="宇宙戦略基金の採択課題", applications=status, rows=rows, path=FUND, checked=data["checked"], schedule=schedule,
                meta="宇宙戦略基金の採択一覧｜企業・大学・開発分野から検索｜UCHU",
                description=f"JAXAが公表した宇宙戦略基金の採択課題{len(rows)}件を、第一期から第三期まで、代表機関・分野・技術で検索。"
                            f'実施予定のある{schedule["count"]}件は終了予定の年で絞り込み、JAXAのPRシート集の該当ページを開けます。',
                image=articles["space-startup-approach"]["img"], fields=fields,
                counts=Counter(r["field"] for r in rows), periods=periods.values(), table=table,
                names=sorted(names.items()), pending=pending, none=none, calls=len(calls), source_calls=calls, adopted=len(known),
                seen_companies=sum(bool(r.get("anchor")) for r in rows), sectors=[(k, s["name"]) for k,s in sectors.items()],
                overview_pending=sum(not r["overview"] for r in rows))


UPDATES = "industry/updates/"


def updates(players, sectors, articles):
    doc = industry.read("industry_updates")
    rows = sorted(doc["updates"], key=lambda x:x["date"], reverse=True)
    validate(rows, doc["checked"])
    months = {}
    for r in rows:
        if not r["fact"] or not r["next"]:
            raise ValueError(r["id"] + " 発表内容")
        if r["company"]:
            c = players[r["company"]]
            r["name"] = c["name"]
            c.setdefault("updates",[]).append(dict(id=r["id"], title=r["title"], date=r["date"]))
        if r["sector"]:
            s = sectors[r["sector"]]
            r["field"] = s["name"]
            s.setdefault("updates",[]).append(r)
        else:
            r["field"] = "分野横断"
        if bool(r.get("supplement"))!=bool(r.get("supplement_label")):
            raise ValueError(r["id"]+" 補足資料")
        r["origin"]="海外" if r.get("overseas") else "国内"
        r["search"] = " ".join([r["title"],r["org"],r["field"],r["tag"],r["fact"],r["origin"],"宇宙産業 企業発表 ニュース"])
        if "cooperation" in r:
            info = r["cooperation"]
            if not info["kind"] or "、" not in info["parties"] or r.get("overseas"):
                raise ValueError(r["id"] + " 提携発表の当事者・区分")
            # 一件に複数の資料がある場合も、国内の主資料の公表月に一度だけ載せる。
            key = r["date"][:7]
            month = months.setdefault(key, dict(key=key, label=f"{key[:4]}年{int(key[5:])}月",
                                                groups={}, count=0))
            month["groups"].setdefault(info["kind"], []).append(r)
            month["count"] += 1
            r["search"] += " " + " ".join([info["kind"], info["parties"], month["label"]])
    latest = sorted([g for g in articles.values() if g.get("publish")],key=lambda g:g["publish"],reverse=True)
    # トップは直近3件に国内の発表がなければ3枠目を直近の国内発表にする。
    digest=rows[:3]
    if digest and all(r.get("overseas") for r in digest):
        domestic=next((r for r in rows if not r.get("overseas")),None)
        if domestic:
            digest[-1]=domestic
    return dict(key="updates", title="宇宙産業の動き", path=UPDATES, rows=rows, checked=doc["checked"],digest=digest,
                origins=Counter(r["origin"] for r in rows), months=list(months.values()),
                meta="宇宙産業のニュースと事業の進捗｜契約・実証・運用を追う｜UCHU",
                description="国内外の宇宙企業や公的機関の発表から、合意・出資・実証・サービス開始・契約変更を区別して整理。"
                            "続報、関係企業、技術開発、次に確かめたい点を分野別に調べられます。",
                image=articles["uchu-buhin-hinshitsu"]["img"], features=latest[:4],
                fields=Counter(x["field"] for x in rows),stages=Counter(x["stage"] for x in rows))


def attach_registry(players, registry):
    """法人の取り違えを防ぐため、照合済みの番号だけから公的な参照先を組み立てる。"""
    used = set()
    for key, number in registry["numbers"].items():
        if (not re.fullmatch(r"[1-9][0-9]{12}", number) or key not in players
                or number in used or int(number[0]) != 9 - sum(
                    int(d) * (1 + i % 2) for i, d in enumerate(reversed(number[1:]))) % 9):
            raise ValueError("掲載先との法人番号の照合 " + key)
        used.add(number)
        players[key]["registry"] = dict(checked=registry["checked"], number=number,
                url="https://info.gbiz.go.jp/hojin/ichiran?hojinBango=" + number)


def connect(players):
    """会社に結び付けられた資料の種類と検索語。募集・実績・採択は別々に扱う。"""
    attach_registry(players, industry.read("company_registry"))
    for c in players.values():
        labels = {"projects":"宇宙戦略基金 採択", "trade_count":"JAXA 競争入札 契約実績", "route_count":"企画競争 技術提案方式", "needs":"公開ニーズ",
                  "cases":"活用事例", "deals":"取引先 企業間の取引と協業", "updates":"企業発表", "sales":"決算 売上高 事業収益","financing":"資金調達",
                  "roles":"採用情報 求人 職種", "startup":"J-Startup 航空 宇宙スタートアップ 宇宙ベンチャー"}
        c["proof"] = [k for k in labels if c.get(k)]
        c["background"] = " ".join([*(labels[k] for k in c["proof"]),
                                    *(x["title"] for x in c.get("projects", [])),
                                    *(x["title"] for x in c.get("cases", [])),
                                    ("Gビズインフォ 法人番号 " + c["registry"]["number"]) if c.get("registry") else ""])
