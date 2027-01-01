"""公開された調達ニーズと手続き。発注・入札と商談会の予定は分けて扱う。"""
from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import re

from . import config, industry
from .bids import fold_line

NEEDS = "nyusatsu/needs/"
MATCHING = "nyusatsu/matching/"
CSV_FILE = NEEDS + "index.csv"
CONDITION_FILE = NEEDS + "conditions.csv"
LABELS = dict(entry="申込・提案期限", event="開催", notice="通知予定", optional="受講期限", next="提出期限")


def timeline(t, now):
    """時刻がない期限は日本時間で翌日になるまで経過扱いにしない。"""
    start = datetime.fromisoformat(t["on"]).replace(tzinfo=config.JST)
    timed = "T" in t["on"]
    if t["kind"] not in LABELS or (t["kind"] == "event") != bool(t.get("end")):
        raise ValueError(t)
    stop = start if timed else start + timedelta(days=1)
    if t.get("end"):
        stop = datetime.fromisoformat(t["on"][:10] + "T" + t["end"]).replace(tzinfo=config.JST)
        if not timed or stop <= start:
            raise ValueError(t)
    day = f"{start.year}年{start.month}月{start.day}日（{'月火水木金土日'[start.weekday()]}）"
    clock = start.strftime("%H:%M") if timed else ""
    if t.get("end"):
        clock += "〜" + t["end"]
    deadline = t["kind"] not in ("event", "notice")
    after = {"event": "開催日程終了", "notice": "通知予定日経過"}.get(t["kind"], "期限経過")
    during = "開催時間内" if timed else ("本日・時刻確認" if deadline else "本日予定")
    before = LABELS[t["kind"]]
    state = "past" if now >= stop else "current" if now >= start else "upcoming"
    if t["kind"] == "entry":
        before = "提案期限" if t["label"] == "各項目の提案" else "申込期限"
    t.update(start=start, stop=stop, timed=timed, day=day, clock=clock, deadline=deadline,
             when=day + (" " + clock if clock else ""), state=state, past=after, current=during,
             upcoming=before, status={"past": after, "current": during, "upcoming": before}[state])


def options(labels, counts):
    return [{"id": key, "name": name, "count": counts[key]} for key, name in labels.items() if counts[key]]


def condition_tables(needs):
    """航空だけの案件と気球を含む全件表、宇宙関連4分野の内訳を別々に出す。"""
    focus = {"ロケット・宇宙機", "人工衛星", "宇宙", "航空宇宙"}
    items = needs["rows"]
    if {r["field"] for r in items} != focus | {"航空", "成層圏気球"}:
        raise ValueError("公開ニーズの集計対象を見直してください")
    tags, flags = needs["tags"], needs["flags"]
    scopes = []
    for key, label in [("space", "宇宙関連4分野"), ("all", "全6分野")]:
        rows = [r for r in items if key == "all" or r["field"] in focus]
        table = []
        for tag, name in [("any", "全工程"), *tags.items()]:
            group = [r for r in rows if tag == "any" or tag in r["tags"]]
            counts = []
            for code, flag in [("total", "すべての条件"), *flags.items()]:
                n = sum(code == "total" or code in r["flags"] for r in group)
                anchor = f"skill-{key}-{tag}-{code}" if n else ""
                counts.append(dict(code=code, n=n, anchor=anchor, label=f"{label}　{name}　{flag}"))
            table.append(dict(tag=tag, name=name, cells=counts,
                              n=len(group), buyers=len({r["buyer"] for r in group})))
        scopes.append(dict(key=key, label=label, rows=table, total=len(rows),
                           overlap=[r["id"] for r in rows if {"r","a"}.issubset(r["flags"])]))
    # 本文で扱う例と分類がずれたら公開前に見直す。
    if (scopes[0]["total"] != 54 or scopes[0]["overlap"]
            or set(scopes[1]["overlap"]) != {f"n1-{k}" for k in "abcdef"}
            or any(r["field"] != "航空" for r in items if r["id"] in scopes[1]["overlap"])):
        raise ValueError("公開ニーズの実績・認証の内訳が変わっています")
    return scopes


def write_conditions(needs):
    url = config.SITE_BASE_URL + "/" + NEEDS
    with (config.DIST_DIR / CONDITION_FILE).open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(["集計範囲", "工程・技術（重複あり）", "項目数", "掲載名の数",
                    *needs["flags"].values(), "集計条件", "北海道資料", "長野資料", "資料確認日", "項目の一覧"])
        for scope in needs["cross"]:
            for row in scope["rows"][1:]:
                cells = row["cells"]
                w.writerow([scope["label"], row["name"], row["n"], row["buyers"],
                            *(x["n"] for x in cells[1:]),
                            "4分野は全6分野から航空のみと成層圏気球を除外。条件の0は明記なし。発注件数ではない。",
                            needs["sources"]["hokkaido"]["url"], needs["sources"]["nagano"]["url"],
                            needs["checked"], url + "#" + (cells[0]["anchor"] or "requirements")])


def prepare(now):
    schedule = industry.read("industry_events")
    needs = industry.read("supplier_needs")
    events = {}
    for e in schedule["events"]:
        if (e["id"] in events or not e["times"] or e["times"][0]["kind"] != "entry"
                or len({t["id"] for t in e["times"]}) != len(e["times"])):
            raise ValueError(e["id"])
        for t in e["times"]:
            timeline(t, now)
            if t["state"] != "past":
                t["calendar"] = f'calendar/match-{e["id"]}-{t["id"]}.ics'
        e["first"] = e["times"][0]
        e["search"] = " ".join([e["title"], e["host"], e["city"], e["mode"], e["type"], e["intro"], e["access"],
                                e["who"], *(t["label"] + " " + t["when"] for t in e["times"])])
        events[e["id"]] = e
    schedule.update(by_id=events, path=MATCHING, key="matching",
                    dates=sum(len(e["times"]) for e in events.values()),
                    h1="宇宙・航空の商談会と技術提案の締切",
                    title="宇宙・航空の商談会と技術提案｜2027年1〜2月の申込・提出期限と参加条件",
                    description="北海道・長野・中部の交流会や商談会とジェグテックの提案情報。参加対象、事前登録、提案書の提出先と締切を確認し、必要な日付をカレンダーに保存できます。")
    tags, flags, fields, buyers, regions = (Counter() for _ in range(5))
    by_id = {}
    for x in needs["rows"]:
        if (x["id"] in by_id or not re.fullmatch(r"[a-z]\d+-[0-9a-z]+", x["id"])
                or not x["tags"] or x["page"] < 1 or not x["title"] or not x["fact"] or not x["tip"]):
            raise ValueError(x["id"])
        src = needs["sources"][x["source"]]
        e = events[x["source"]]
        x.update(region=src["name"], pdf=src["url"] + "#page=" + str(x["page"]),
                 entry=e["first"], meeting=e["label"], label=src["name"] + " " + x["number"],
                 processes=[needs["tags"][i] for i in x["tags"]], conditions=[needs["flags"][i] for i in x["flags"]])
        x["search"] = " ".join([x["label"], x["buyer"], needs["aliases"][x["buyer"]], x["field"], x["title"],
                                x["fact"], *x["processes"], *x["conditions"], x["words"],
                                "認証不要 認証不問" if "a" in x["flags"] else "",
                                "実績不問" if "r" in x["flags"] else "",
                                "NDA" if "n" in x["flags"] else ""])
        tags.update(set(x["tags"]))
        flags.update(set(x["flags"]))
        fields[x["field"]] += 1
        buyers[x["buyer"]] += 1
        regions[x["source"]] += 1
        by_id[x["id"]] = x
    for src, info in needs["sources"].items():
        info.update(count=regions[src], entry=events[src]["first"], label=events[src]["label"])
        events[src]["count"] = regions[src]
    for case in needs["cases"]:
        case["items"] = [by_id[k] for k in case["pair"]]
    count = len(by_id)
    needs.update(path=NEEDS, key="needs", by_id=by_id, count=count, csv=CSV_FILE,
                 cross=condition_tables(needs), cross_csv=CONDITION_FILE,
                 buyers=buyers, fields=fields, tag_options=options(needs["tags"], tags),
                 flag_options=options(needs["flags"], flags), flag_counts=flags,
                 h1=f"宇宙・航空の公開ニーズ{count}件",
                 title=f"宇宙・航空の公開ニーズ{count}件｜切削・検査・部品調達を工程と条件で探す",
                 description=f"北海道の交流会と長野県の商談会で公表された{count}項目を検索。切削、溶接、基板実装などの工程や、実績・認証の条件で絞り、原資料の番号と提案時の確認点を比べられます。")
    return dict(needs=needs, matching=schedule)


def attach_companies(pages, companies):
    """対応する企業の募集品目へ案内する。連絡方法は常設の窓口と分けて示す。"""
    needs = pages["needs"]
    by_id = {c["id"]: c for c in companies}
    seen = set()
    for buyer, key in needs["directory"].items():
        if key not in by_id or buyer not in needs["buyers"] or key in seen:
            raise ValueError("公開ニーズと企業の対応を確認してください " + buyer)
        seen.add(key)
        items = [x for x in needs["rows"] if x["buyer"] == buyer]
        items[0]["anchor"] = key
        regions = list(dict.fromkeys(x["region"] for x in items))
        by_id[key]["needs"] = dict(count=len(items), regions="・".join(regions),
                                   organizer=any(x["source"] == "nagano" for x in items))
        by_id[key]["keywords"] += " 公開ニーズ 商談会"


def export(pages, now, escape):
    def utc(t):
        return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    (config.DIST_DIR / "calendar").mkdir(exist_ok=True)
    for e in pages["matching"]["events"]:
        for t in e["times"]:
            if "calendar" not in t:
                continue
            desc = (t["desc"] + "\n" + e["caveat"] + "\n" + e["links"][0][1])
            suffix = "期限" if t["deadline"] else ""
            if not t["timed"] and t["deadline"]:
                suffix += "（時刻の明記なし）"
            lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "CALSCALE:GREGORIAN", "PRODID:-//UCHU//matching//JA",
                     "BEGIN:VEVENT", f'UID:match-{e["id"]}-{t["id"]}@{config.SITE_DOMAIN}', "DTSTAMP:" + utc(now),
                     ("DTSTART:" + utc(t["start"]) if t["timed"] else "DTSTART;VALUE=DATE:" + t["start"].strftime("%Y%m%d")),
                     "SUMMARY:" + escape(t["label"] + suffix + "｜" + e["label"]), "DESCRIPTION:" + escape(desc),
                     "URL:" + config.SITE_BASE_URL + "/" + MATCHING + "#" + e["id"]]
            if t["kind"] == "event":
                lines += ["DTEND:" + utc(t["stop"]), "LOCATION:" + escape(e["place"])]
            else:
                lines.append("TRANSP:TRANSPARENT")
            lines += ["END:VEVENT", "END:VCALENDAR"]
            (config.DIST_DIR / t["calendar"]).write_bytes(("\r\n".join(map(fold_line, lines)) + "\r\n").encode("utf-8"))
    # 公開概要を基に編集した工程・条件の索引。詳細資料や入力したメモは収録しない。
    path = config.DIST_DIR / CSV_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        write = csv.writer(stream).writerow
        write(["資料と番号", "掲載名", "分野", "見出し", "工程・技術（複数可）", "明記された条件（空欄は不明）",
               "公開資料", "確認日", "解説", "手続き（長野は事務局経由）"])
        for x in pages["needs"]["rows"]:
            write([x["label"], x["buyer"], x["field"], x["title"], "、".join(x["processes"]), "、".join(x["conditions"]),
                   x["pdf"], pages["needs"]["checked"], config.SITE_BASE_URL + "/" + NEEDS + "#need-" + x["id"],
                   config.SITE_BASE_URL + "/" + MATCHING + "#" + x["source"]])
    write_conditions(pages["needs"])


def schema(page):
    is_needs = page["key"] == "needs"
    path = page["path"]
    if is_needs:
        entries = [(x["label"] + " " + x["buyer"] + "｜" + x["title"], path + "#need-" + x["id"]) for x in page["rows"]]
        refs = [x["url"] for x in page["sources"].values()]
    else:
        entries = [(e["title"], path + "#" + e["id"]) for e in page["events"]]
        refs = [e["links"][0][1] for e in page["events"]]
    ld = industry.collection(page["h1"], path, entries)
    url = config.SITE_BASE_URL + "/" + path
    ld[0].update(description=page["description"], citation=refs,
                 image=config.SITE_BASE_URL + "/static/img/needs/" + page["key"] + ".webp")
    if is_needs:
        ld.append({"@context": "https://schema.org", "@type": "Dataset", "name": page["h1"] + "の工程・条件別索引",
                   "description": "北海道・長野の公開資料の項目ごとに、工程と明記された条件をUCHU編集部が複数分類。1項目1行。空欄は条件がないことを意味しません。発注件数や参加資格の統計には使えません。",
                   "url": url + "#method", "citation": refs, "inLanguage": "ja", "isAccessibleForFree": True,
                   "creator": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL},
                   "variableMeasured": ["公開番号", "掲載名", "分野", "工程・技術", "条件"],
                   "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv",
                                    "contentUrl": config.SITE_BASE_URL + "/" + CSV_FILE}})
        ld.append({"@context":"https://schema.org", "@type":"Dataset",
                   "name":"宇宙・航空の公開ニーズを工程と参加条件で比較",
                   "description":"公表された16工程と6条件の組み合わせ。全分野と、航空のみ・気球を除いた4分野を別に集計しました。",
                   "url":url+"#requirements", "citation":refs, "inLanguage":"ja", "isAccessibleForFree":True,
                   "creator":ld[-1]["creator"], "variableMeasured":["工程", "項目数", *page["flags"].values()],
                   "distribution":{"@type":"DataDownload","encodingFormat":"text/csv",
                                   "contentUrl":config.SITE_BASE_URL+"/"+CONDITION_FILE}})
    return ld
