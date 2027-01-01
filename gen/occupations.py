"""職種を公式の採用資料から比較する。募集要項の掲載と受付の有無は別に扱う。"""
from collections import Counter
import csv
from datetime import date
from . import answers, config, industry, research, statistics_index

PATH = "industry/jobs/"
FILE = PATH + "roles.csv"
STUDY = "https://www8.cao.go.jp/space/skill/kaisai.html"
HEAD = ["分野","職種の例","会社・機関","勤務地の例","仕事","応募条件の抜粋","歓迎する経験の例",
        "学歴に関する記載","確認時の状況","締切の記載","募集上の名称","公式の募集要項","公式の採用一覧",
        "資料確認日","UCHU"]


def prepare(firms, articles, now):
    data = industry.read("job_examples")
    rows, checked = data["rows"], data["checked"]
    research.validate(rows, checked)
    keys = set()
    organizations = {}
    for r in rows:
        key = r["company"]
        ref = r["firm"]
        if (r["url"] in keys or not all(r.get(k) for k in (
                "company", "field", "location", "work", "must", "welcome",
                "study", "status", "name", "more"))):
            raise ValueError("職種資料の欠損・重複 " + r["id"])
        keys.add(r["url"])
        if organizations.setdefault(key,ref) != ref or (not ref and key != "JAXA"):
            raise ValueError("会社と採用情報の対応 " + key)
        if ref:
            caption = key+"　"+r["title"] if r.get("group") else r["title"]
            firms[ref].setdefault("roles", []).append((caption, r["id"]))
        if r.get("date"):
            if date.fromisoformat(r["date"]) > date.fromisoformat(checked) or not r.get("date_kind"):
                raise ValueError("募集要項の出典日 " + key)
        r["dates"] = r.pop("deadlines", [])
        answers.timeline(r, now)
        r["date_text"] = "、".join(d["label"]+" "+d["day"] for d in r.get("deadlines",[])) or "日時の掲載なし"
        r["source"] = r["status"] + (" " + r["date_kind"] + " " + r["date"] if r.get("date") else "")
        r["search"] = " ".join([key, r["title"], r["name"], r["field"], r["location"], r["work"],
                                r["must"], r["welcome"], r["words"], r["study"], r.get("other", "")])
        r["entry"] = "新卒を含む" if r["field"] == "新卒の技術職など" else "職種別"
        if r.get("other"):
            r["entry"] += "|異業種経験"
    labels = Counter(r["field"] for r in rows)
    counts = Counter(r["company"] for r in rows)
    title = "宇宙の求人と職種を比べる"
    firms_count = sum(bool(x) for x in organizations.values())
    lead = (f"国内{firms_count}社とJAXAの募集要項{len(rows)}件から、どんな仕事にどの経験が必要かを比較します。"
            "機械設計や組み込み開発のほか、調達・営業・法務も調べられます。")
    sources = list(dict.fromkeys(u for r in rows for u in (r["url"], r["more"])))
    return dict(key="jobs", path=PATH, title=title, file=FILE, checked=checked, rows=rows,
                meta="宇宙産業の求人と職種｜衛星・ロケット企業とJAXAの応募条件・必要スキル｜UCHU",
                description=lead, fields=labels, employers=counts, study=STUDY, firms=firms_count,
                transfer=sum(1 for r in rows if r.get("other")),
                image=research.cover(articles,"space-order-cycle-cashflow"),
                datasets=[statistics_index.schema("宇宙産業の職種と応募条件の例",
                    lead+"確認日現在の職種研究用の資料です。受付中の募集件数を表す集計ではありません。",
                    PATH+"#method", [("宇宙産業の職種比較",FILE)], sources, HEAD[:11])])


def write(page):
    out = config.DIST_DIR / FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(HEAD)
        for r in page["rows"]:
            w.writerow([r[k] for k in ("field","title","company","location","work","must","welcome",
                       "study","source","date_text","name","url","more")] + [
                        page["checked"], config.SITE_BASE_URL + "/" + PATH + "#" + r["id"]])


def index(page, add):
    add("仕事・採用",page["title"],PATH,page["description"],
        "求人情報 宇宙の仕事 宇宙業界 会社 職種 転職 就職 新卒 採用サイト 中途採用 JAXA 募集要項 宇宙企業 必須条件 エンジニア")
    for r in page["rows"]:
        title = r["company"]+"　"+r["title"]
        add("仕事・採用",title,PATH+"#"+r["id"],r["location"]+" ・ "+r["work"],
            "宇宙 求人 採用 職種 " + r["search"]+" "+r["entry"].replace("|"," "))
