"""公募や商談の手続きと催事の初日を区別した、次に確認する日の索引。"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import re

from . import bids, config, industry, research

PATH = "nyusatsu/calendar/"
ONGOING = (
    ("jaxa-events", "JAXAの有人宇宙技術に関するイベント・セミナー", "「きぼう」や国際宇宙ステーションの利用・実験に関心がある方へ。研究会や説明会の対象、申込方法は各回の案内で確認します。",
     "https://humans-in-space.jaxa.jp/event/", "ISS JAXA 技術セミナー 利用説明会 研究者 企業 イベント一覧"),
    ("co-create", "J-SPARCの事前対話", "JAXAと組んで事業を作りたい企業向け。事業の構想と、どの部分でJAXAと協力したいかを整理して相談します。",
     "https://aerospacebiz.jaxa.jp/solution/j-sparc/outline/","JAXA 新事業 共創 事業提案 共同開発 宇宙ビジネス"),
    ("kibo-materials", "「きぼう」の静電浮遊炉で行う材料研究", "試料1種類、3個を基本とする有償の宇宙実験です。締切はなく、具体的な実験日はJAXAと調整します。",
     "https://humans-in-space.jaxa.jp/kibouser/subject/invitation/elf/68551.html", "JAXA 材料実験 ISS ELF 微小重力 民間利用 通年募集 金属 熱物性"),
    ("orbit-test", "革新的衛星技術実証の通年公募", "新しい部品や技術を宇宙で試したいときに。募集の単位や各号機の選定時期は、JAXAの案内を確認してください。",
     "https://www.kenkai.jaxa.jp/kakushin/index.html", "JAXA 実証 軌道上 衛星部品 実験"),
    ("rfi", "宇宙探査イノベーションハブへの情報提供", "探査に使える技術やアイデアを伝える窓口です。情報提供（RFI）と研究提案の募集（RFP）には異なる手続きがあります。",
     "https://www.ihub-tansa.jaxa.jp/rfi/RFI_notice.html", "JAXA RFI RFP 研究開発 探査 技術提案"),
    ("atla", "防衛装備庁の調達・公募情報", "当サイトの一覧には同庁の全件を収録していません。装備庁が公開する公告や公募の種類ごとに、掲載先を確認できます。",
     "https://www.mod.go.jp/atla/choutatsu.html","ATLA 防衛装備庁 公式窓口 調達情報")
)


def parse(value):
    t = datetime.fromisoformat(value)
    if len(value) == 10:
        return t.replace(tzinfo=config.JST)
    if t.utcoffset() != timedelta(hours=9):
        raise ValueError("開催時刻には日本時間の指定が必要 " + value)
    return t


def format_at(value):
    t = parse(value)
    label = f"{t.year}年{t.month}月{t.day}日（{'月火水木金土日'[t.weekday()]}）"
    return label + (t.strftime(" %H:%M") if "T" in value else "")


def span(a, b):
    if a == b:
        return format_at(a)
    suffix = b[11:16] if a[:10] == b[:10] else format_at(b)
    return format_at(a) + "〜" + suffix


def cutoff(value):
    return parse(value) + (timedelta() if "T" in value else timedelta(days=1))


def write_date(r, value, label, now, escape, extra=False):
    """日付のみは終日、時刻指定はUTCで保存。締切そのものに架空の終了時刻は付けない。"""
    if cutoff(value) <= now:
        return ""
    key = r["id"] + ("-reception" if extra else "")
    url = r["special"]["url"] if extra else r["url"]
    def utc(t):
        return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//UCHU//Industry Calendar//JA",
             "CALSCALE:GREGORIAN", "BEGIN:VEVENT", "UID:industry-" + key + "@" + config.SITE_DOMAIN,
             "DTSTAMP:" + utc(now)]
    if "T" in value:
        lines.append("DTSTART:" + utc(parse(value)))
    else:
        lines.append("DTSTART;VALUE=DATE:" + value.replace("-", ""))
        if r["deadline_kind"] and not extra:
            label += "（締切時刻の明記なし）"
    if not r["deadline_kind"] and not extra:
        if "T" in r["end"]:
            lines.append("DTEND:" + utc(parse(r["end"])))
        else:
            lines.append("DTEND;VALUE=DATE:" + cutoff(r["end"]).strftime("%Y%m%d"))
        lines.append("LOCATION:" + escape(r["place"]))
    note = r["action"] + "\n" + r["caveat"] + "\n" + url
    lines += ["SUMMARY:" + escape(label + "｜" + r["title"]), "DESCRIPTION:" + escape(note),
              "URL:" + url, "TRANSP:TRANSPARENT", "END:VEVENT", "END:VCALENDAR"]
    path = "calendar/industry-" + key + ".ics"
    dest = config.DIST_DIR / path
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes(("\r\n".join(map(bids.fold_line, lines)) + "\r\n").encode())
    return path


def stamp(row, at, now):
    moment = parse(at)
    end = cutoff(at)
    row.update(at=at, day=moment.day, month=moment.month, year=moment.year, date_label=format_at(at),
               weekday="月火水木金土日"[moment.weekday()], clock=moment.strftime("%H:%M") if "T" in at else "",
               expires=end.isoformat(), past=end<=now)
    return row


def special_dates(src, now, escape):
    events = []
    for r in src:
        start, end = parse(r["start"]), parse(r["end"])
        if (end < start or ("T" in r["start"]) != ("T" in r["end"])
                or not re.fullmatch("[a-z0-9-]+",r["id"])):
            raise ValueError(r["id"] + " 開催日を確認")
        due = r["deadline"]
        is_due = bool(due and not r.get("use_start"))
        if due and (parse(due) > start) == is_due:
            raise ValueError(r["id"] + " 開始後の登録締切を通常の申込期限にしない")
        stamp(r, due if is_due else r["start"], now)
        r.update(deadline_kind=is_due, event_label=span(r["start"], r["end"]), category="event",
                 due_label=format_at(due) if due else "", where=r["organizer"],
                 search=" ".join([r["area"], r["place"], r["field"], r["organizer"], r["audience"], r["title"]]))
        label = r["label"]
        if is_due and "必着" not in label:
            label += "期限"
        r["calendar"] = write_date(r, r["at"], label, now, escape)
        if "special" in r:
            s = r["special"]
            s["label_date"] = format_at(s["date"])
            s["calendar"] = write_date(r, s["date"], s["label"], now, escape, extra=True)
        events.append(r)
    return events


def call_dates(src, now, escape):
    """公募は提出期限と利用期間を分離。未記載の開催日時や会場を補わない。"""
    for r in src:
        at = r["deadline"]
        stamp(r, at, now)
        r.update(deadline_kind=True, category="call", event_label=r.get("period", ""),
                 where=r["organizer"], search=" ".join([r["area"], r["field"], r["organizer"],
                         r["audience"], r["title"], "求人 就職" if r["field"] == "採用" else "公募 申請", r.get("fee", "")]))
        label = r["label"] if "必着" in r["label"] else r["label"] + "期限"
        r["calendar"] = write_date(r, at, label, now, escape)
    return src


def prepare(proc, business, now, escape):
    src = industry.read("space_dates")
    rows = special_dates(src["events"], now, escape)
    rows.extend(call_dates(src["calls"], now, escape))
    for e in business["matching"]["events"]:
        t = e["first"]
        at = t["start"].isoformat() if t["timed"] else t["on"]
        event = next((p for p in e["times"] if p["kind"]=="event"), None)
        rows.append(stamp(dict(id="meet-" + e["id"], title=e["title"], field="商談・提案", category="match",
                       url=e["links"][0][1], more_path="nyusatsu/matching/#"+e["id"], area=e["city"],
                       label=t["label"], where=e["host"], search=e["search"], deadline_kind=True,
                       audience=e["who"], action=t["desc"], caveat=e["caveat"], place=e["place"],
                       calendar=t.get("calendar"), event_label=event["when"] if event else ""), at, now))
    for r in proc["open"]:
        day, clock = r["next_date"], r.get("next_time")
        at = day + ("T" + clock + ":00+09:00" if clock else "")
        url = r.get("source_url") or r.get("url")
        if not url or not url.startswith("https://"):
            url = config.SITE_BASE_URL+"/nyusatsu/#bid-"+r["id"]
        rows.append(stamp(dict(id="agenda-"+r["id"], title=r["name"], field="入札・公募", category="bid",
                       url=url, more_path="nyusatsu/#bid-"+r["id"], area=r["category"],
                       label=r["next_label"], where=r["org"], search=" ".join(filter(None, [r.get("contract_no"),
                            r.get("official"),r.get("eligibility"),r.get("method"),r.get("note")])),
                       deadline_kind=True, caution=r.get("caution"), action=r.get("note") or "",
                       audience=r.get("eligibility") or "", place="", calendar=r.get("calendar") if not r.get("caution") else ""),
                       at, now))
    research.validate(rows, src["checked"])
    rows.sort(key=lambda r:(r["past"],r["at"][:10],r["clock"],r["title"]))
    return dict(key="agenda", path=PATH, title="宇宙産業の締切とイベント", rows=rows, checked=src["checked"],
                meta="宇宙産業カレンダー｜入札・補助金・商談会・展示会の締切と日程｜UCHU",
                description="宇宙関連の入札で先に必要な手続き、企業商談会の申込、展示会出展、研究発表、採用、試験設備の利用募集を日付順に掲載。主催者、参加条件、資料を確認し、予定をカレンダーに保存できます。",
                image=dict(**business["matching"]["img"], folder="needs", file="matching.webp",
                           source_url=business["matching"]["img"]["url"]), standing=ONGOING,
                fields=Counter(x["field"] for x in rows), active=[r for r in rows if not r["past"]])
