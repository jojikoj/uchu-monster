"""実務上の問いから比較材料、読者が次に調べる先、根拠に進むための索引。"""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
import re
from urllib.parse import urlsplit

from . import config, industry, qualified, research, statistics_index

GROUPS = ("entry", "parts", "materials", "sourcing", "research", "local", "business", "field", "mission", "careers")
PREFIX = "industry/"


def lab_example(testing):
    """料金表を二重管理しない。掲載の例と金額が変わったら記事も点検する。"""
    def fees(code, lab):
        r = next(v for v in testing[code]["rows"] if v["id"] == lab)
        if any(f[1] != "日" for f in r["rates"]):
            raise ValueError("設備の日額を確認 " + lab)
        return [(day, prep) for _, _, day, prep in r["rates"]]
    t = fees("thermal-vacuum", "kyutech-large")
    v = fees("vibration", "kyutech")
    if (t != [(95000,50000),(50000,50000)]
            or v != [(95000,0),(50000,0),(95000,20000),(50000,20000)]):
        raise ValueError("九工大の料金表と試算例を更新")
    return dict(thermal=t[0][0], start=t[0][1], vibration=v[0][0], option=v[2][1],
                self_thermal=t[1][0], self_vibration=v[1][0],
                total=sum(t[0])+sum(v[0]))


def response_times(sample):
    """資料記載の現地時刻から計算。相対時間欄の丸め値には依存しない。"""
    def elapsed(start, finish):
        minutes = int((finish - start).total_seconds() // 60)
        h, m = divmod(minutes, 60)
        return dict(minutes=minutes, label=(f"{h}時間" if h else "")+(f"{m}分" if m or not h else ""))

    def local(raw):
        return datetime.strptime(raw, "%Y-%m-%dT%H:%M")

    def stamp(t):
        return f"{t.month}月{t.day}日 {t:%H:%M}"

    report = local(sample["report"])
    views = []
    for i, label in enumerate(["撮影時刻から", "撮影依頼の登録から"]):
        rows = []
        for times in sample["passes"]:
            ordered, taken, generated = map(local, times)
            if not ordered <= taken <= generated <= report:
                raise ValueError("撮影・生成・報告の順序")
            origin = taken if i == 0 else ordered
            rows.append(dict(start=stamp(origin), generated=stamp(generated),
                             data=elapsed(origin, generated), report=elapsed(origin, report)))
        views.append(dict(label=label, rows=rows))
    scale = max(row["report"]["minutes"] for v in views for row in v["rows"])
    if not scale:
        raise ValueError("報告までの所要時間")
    for v in views:
        for row in v["rows"]:
            for key in ("data", "report"):
                row[key]["width"] = round(100 * row[key]["minutes"] / scale, 3)
    return dict(title=sample["title"], report=stamp(report), source=sample["source"], year=report.year, views=views)


def timeline(row, now):
    for label, raw in row.get("dates", []):
        moment = datetime.fromisoformat(raw)
        if len(raw)==10:
            end = moment.replace(tzinfo=config.JST)+timedelta(days=1)
        else:
            if moment.utcoffset()!=timedelta(hours=9):
                raise ValueError("締切は日本時間で設定 " + row["id"])
            end = moment
        row.setdefault("deadlines",[]).append(dict(label=label, date=raw, expires=end.isoformat(),
                past=now>=end, day=f"{moment.year}年{moment.month}月{moment.day}日" +
                (f" {moment:%H:%M}" if len(raw)>10 else "")))


def attach_calendars(pages, agenda, matching):
    """日付や時刻未定の扱いが同じ予定だけを再利用する。"""
    by_id = {r["id"]: (r["expires"], r.get("calendar")) for r in agenda["rows"]}
    for event in matching["events"]:
        for item in event["times"]:
            by_id["match-"+event["id"]+"-"+item["id"]] = (
                item["stop"].isoformat(), item.get("calendar"))
    for page in pages.values():
        for row in page["rows"]:
            if "calendars" not in row:
                continue
            for deadline, key in zip(row["deadlines"], row["calendars"], strict=True):
                expires, path = by_id[key]
                if deadline["expires"] != expires or bool(path) == deadline["past"]:
                    raise ValueError("締切と予定を照合 " + key)
                deadline["calendar"] = path


def validate_source(label, url):
    parsed = urlsplit(url)
    if (not label or parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.hostname == "uchu.monster" or any(c.isspace() for c in url)):
        raise ValueError("資料へのリンク " + url)


def validate_comparison(row):
    """比較する2件を、本文で挙げた一次資料に結び付ける。"""
    sample = row["comparison"]
    cited = {url for item in row["evidence"] for _, url in item["refs"]}
    if (not sample["title"] or len(sample["entries"]) != 2 or not all(sample["entries"])
            or len(sample["sources"]) != 2 or not set(sample["sources"]) <= cited
            or not sample["rows"] or any(len(x) != 3 or not all(x) for x in sample["rows"])
            or len({x[0] for x in sample["rows"]}) != len(sample["rows"])):
        raise ValueError("比較表の2例と一次資料 " + row["id"])


def prepare(articles, testing, now):
    pages, ids = {}, set()
    for code in GROUPS:
        doc = industry.read("questions/"+code)
        checked = date.fromisoformat(doc["checked"])
        if (doc["key"]!=code or not doc["rows"] or not doc["title"] or not doc["lead"]):
            raise ValueError("目的別の記事 " + code)
        path = PREFIX+code+"/"
        page = dict(doc, path=path, group=code, key="answers", description=doc["lead"],
                    image=research.cover(articles, doc["image"]), meta=doc["meta"]+"｜UCHU", file=path+"sources.csv")
        sources = set()
        for row in page["rows"]:
            if (row["id"] in ids or not row["title"].endswith("？")
                    or not row["lead"] or not row["check"] or not row["keywords"]
                    or not row["links"] or len(row["evidence"])<2):
                raise ValueError("問い・結論・比較材料 " + row["id"])
            ids.add(row["id"])
            row["checked"] = row.get("checked",doc["checked"])
            if date.fromisoformat(row["checked"])>checked:
                raise ValueError("確認日 " + row["id"])
            timeline(row, now)
            if row.get("calculator")=="launch":
                row["plan_year"] = now.year
                row["plan_month"] = now.month
            if row.get("calculator")=="lab":
                row["lab"] = lab_example(testing)
            if row.get("calculator")=="satcom":
                p=row["plan"]
                if not (p["support"]>0 and p["fees"] and p["terminals"] and p["terminals"][0][1]==0
                        and all(n and type(y) is int and y>=0 for n,y in p["fees"]+p["terminals"])):
                    raise ValueError("衛星通信の料金表")
                p["total"]=p["support"]+p["fees"][0][1]
            for text, href in row["links"]:
                if not text or not re.fullmatch(r"(?:[a-z0-9-]+/)+(?:#[a-z0-9_-]+)?", href):
                    raise ValueError("関連記事へのリンク " + href)
            terms = [row["keywords"],row["lead"],row["topic"],row["check"]]
            refs = 0
            for ex in row["evidence"]:
                if not ex["item"] or not ex["text"] or not ex["refs"]:
                    raise ValueError("比較の材料とその一次資料 " + row["id"])
                terms += [ex["item"],ex["text"]]
                for name,url in ex["refs"]:
                    validate_source(name,url)
                    terms.append(name)
                    refs += 1
                    sources.add(url)
            if "response_times" in row:
                sample = row["response_times"]
                if not any(sample["source"] == url for ex in row["evidence"] for _, url in ex["refs"]):
                    raise ValueError("観測時刻の出典 " + row["id"])
                row["observations"] = response_times(sample)
            if "comparison" in row:
                validate_comparison(row)
                sample = row["comparison"]
                terms += [sample["title"], *sample["entries"], "比較表 記入用 CSV"]
                terms.extend(v for cells in sample["rows"] for v in cells)
            row["search"] = " ".join(terms)
            row["refs"] = refs
            row["url"] = row["evidence"][0]["refs"][0][1]
        research.validate(page["rows"],doc["checked"])
        page["sources"] = len(sources)
        page["datasets"] = [statistics_index.schema(page["title"]+"の出典と確認事項",
                "読者の問い別に一次資料や事業者の公表内容と確認日を整理。1件の資料を複数の問いで参照する場合があります。",
                page["path"]+"#sources", [(page["label"]+"・資料一覧",page["file"])],
                sorted(sources), ["テーマ","問い","確認したこと","参照した資料","確認日"])]
        if code=="parts":
            qualified.prepare(page)
        pages[code] = page
    menu = [(p["path"],p["label"]) for p in pages.values()]
    for page in pages.values():
        page["menu"] = menu
    return pages


def check_awards(pages, hub):
    """契約例の金額、日付、契約先と一次資料のページを契約一覧の各行と突き合わせる。"""
    lookup = {
        hub[kind]["path"] + "#" + row["id"]: row
        for kind in ("history", "routes") for row in hub[kind]["rows"]
    }
    for page in pages.values():
        for question in page["rows"]:
            for example in question["evidence"]:
                if "record" not in example:
                    continue
                contract = lookup.get(example["record"])
                if not contract:
                    raise ValueError("契約例の参照先 " + example["record"])
                name = contract.get("party") or contract["name"]
                stamp = contract["date"].replace("-", "/")
                prefix = f'{stamp}　{name}と{contract["price"]:,}円で契約。'
                if (not example["text"].startswith(prefix)
                        or contract["url"] not in {url for _, url in example["refs"]}):
                    raise ValueError("契約例の記述と原表を照合 " + example["record"])


def write(page):
    out=config.DIST_DIR/page["file"]
    out.parent.mkdir(parents=True,exist_ok=True)
    if "qualified" in page:
        qualified.write(page["qualified"])
    with out.open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["テーマ","問い","確認したこと","要点","資料名","出典","確認日","UCHU"])
        for r in page["rows"]:
            for v in r["evidence"]:
                for name,url in v["refs"]:
                    w.writerow([r["topic"],r["title"],v["item"],v["text"],name,url,r["checked"],
                                config.SITE_BASE_URL+"/"+page["path"]+"#"+r["id"]])


def index(pages, add):
    add("仕事の疑問","宇宙産業の仕事を目的別に調べる",PREFIX+"#questions","技術の提案・衛星の開発と利用・地域の支援・企業と職種",
        "Q&A 仕事 質問 宇宙産業への参入 よくある質問 調べ方 事例集")
    for p in pages.values():
        add("仕事の疑問",p["title"],p["path"]," ・ ".join(r["topic"] for r in p["rows"]),
            p["label"]+" "+p["meta"]+" "+p["lead"])
        if "qualified" in p:
            z = p["qualified"]
            for g in z["groups"]:
                add("認定部品",g["group"]+"のJAXA認定メーカー",p["path"]+"#cert-"+g["id"],
                    f"認定一覧の{g['n']}社・{g['total']}行と有効期限",
                    "宇宙用部品 認定部品一覧 QML QPL " + " ".join(dict.fromkeys(x["name"] for x in g["rows"])))
        for r in p["rows"]:
            add("仕事の疑問",r["title"],p["path"]+"#"+r["id"],r["lead"],r["search"])
