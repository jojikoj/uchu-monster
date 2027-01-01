"""公示、提出、事前手続きの期日を混同しない。人手で照合した事項は公告URLが同じときだけ反映。"""
from __future__ import annotations

import calendar
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlencode

from . import config, industry


GROUPS = {
    "open": "期限前",
    "check": "期限未判明",
    "follow": "先行手続きが終了",
    "notice": "随意契約の公示",
    "closed": "掲載履歴",
}


def instant(day, clock):
    """日だけなら翌日0時に表示を切り替える。読者には架空の締切時刻を表示しない。"""
    if not day:
        return None
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(clock or "00:00"), config.JST) + (
        timedelta(0) if clock else timedelta(days=1))


def portal_fields(summary):
    text = unicodedata.normalize("NFKC", summary or "")
    number = re.search(r"調達案件番号\s*([0-9]{10,24})", text)
    publ = re.search(r"公開終了日\s*(?:令和\s*(\d+)|(\d{4}))年(\d{1,2})月(\d{1,2})日", text)
    other = re.search(r"掲載期間[: ]*.*?[〜~]\s*(\d{4})年(\d+)月(\d+日|末)", text)
    end = None
    try:
        if publ:
            year = int(publ[1]) + 2018 if publ[1] else int(publ[2])
            end = date(year, int(publ[3]), int(publ[4])).isoformat()
        elif other:
            year, month = int(other[1]), int(other[2])
            day = calendar.monthrange(year, month)[1] if other[3] == "末" else int(other[3][:-1])
            end = date(year, month, day).isoformat()
    except (ValueError, OverflowError):
        pass
    return number[1] if number else "", end


def with_direct(items):
    """発注元の資料から補足する。取得時刻や配信元の状態は収集データだけで判定する。"""
    extra = industry.read("direct_procurement")
    merged = dict(items)

    def normalize(name):
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", name)).casefold()

    for key, row in extra["records"].items():
        if (key in merged or not re.fullmatch("[a-z0-9-]+", key)
                or date.fromisoformat(row["issued"]) > date.fromisoformat(extra["checked"])
                or not row["url"].startswith("https://")
                or not row["deadline_time"] or not row["eligibility"] or not row["note"]):
            raise ValueError("発注元で照合した公告の形式 " + key)
        name = normalize(row["official"])
        # 同じ公示の自動取得に訂正や取り消しがあれば、手元の期日は採用しない。
        matches = [k for k, v in items.items() if v.get("url") == row["url"] or
                   (v.get("issued") == row["issued"] and name in normalize(v["name"]))]
        if any(merged[k].get(flag) for k in matches for flag in ("cancellation", "correction")):
            continue
        for k in matches:
            del merged[k]
        merged[key] = dict(row, reviewed=extra["checked"], source="direct")
    return merged


def prepare(items, now, categorize):
    now = now.astimezone(config.JST)
    today = now.date().isoformat()
    edits = industry.read("procurement_notes")
    groups = {key: [] for key in GROUPS}
    code_re = re.compile(r"[（(](RE-\d+)[）)]")
    cancelled = {m[1] for r in items.values() if "取消" in r["name"] for m in [code_re.search(r["name"])] if m}
    for key, source in items.items():
        if "質問回答" in source["name"] or ("取消" in source["name"] and not source.get("cancellation")):
            continue
        r = dict(source, id=key)
        m = code_re.search(r["name"])
        r["cancelled"] = bool(r.get("cancellation") or (m and m[1] in cancelled))
        r["category"] = categorize(unicodedata.normalize("NFKC", r["name"]))
        number, posting = portal_fields(r["name"] + " " + r.get("summary", ""))
        r["posting_end"] = posting
        if number:
            r["contract_no"] = number
        if "調達種別一般競争入札" in r.get("summary", ""):
            r["method"] = "一般競争入札"
        note = edits["records"].get(key)
        if r.get("correction") and (not note or note.get("correction") != r.get("correction")
                                    or note.get("source_url") != r.get("url")):
            # 訂正後の内容を照合するまでは旧公告の日付を募集期限に使わない。
            r.update(deadline=None, deadline_time=None, note="発注元に訂正のお知らせがあります。訂正文と当初の公告を両方ご覧ください。")
        elif note and note.get("source_url") == r.get("url"):
            r.update(note)
            r["reviewed"] = edits["checked"]
        if edits["unavailable"].get(key) == r.get("url") and r.get("url"):
            r.update(url="", expired_link=True)
        if r.get("url") and r["url"].startswith("https://www.p-portal.go.jp/"):
            r["portal"] = True
        if r.get("portal") and r.get("reviewed"):
            r["kkj"] = config.KKJ_API + "?" + urlencode(
                {"Query": r["name"].split("】")[-1].split("（")[0], "CFT_Issue_Date": r["issued"] + "/" + r["issued"]})
        day, clock = r.get("deadline"), r.get("deadline_time")
        invalid = False
        if day:
            try:
                invalid = day < (r.get("issued") or "") or not instant(day, clock)
            except (ValueError, OverflowError):
                invalid = True
        if invalid:
            r.update(deadline=None, deadline_time=None, caution=True,
                     note="原文の提出期限と公告日の前後関係または時刻に不整合があります。発注機関にご確認ください。")
            day, clock = None, None
        r.setdefault("due_label", "参加資料の提出" if r.get("method") == "参加者確認公募" else "提出期限")
        last = instant(day, clock)
        early = None
        if r.get("advance"):
            r["before_date"], _, r["before_time"] = r["advance"].partition(" ")
            early = instant(r["before_date"], r["before_time"])
        r["ends"] = last.isoformat() if last else ""
        r["starts"] = early.isoformat() if early else ""
        r["advance_passed"] = bool(early and early <= now)
        if r["cancelled"]:
            state = "closed"
        elif r.get("notice"):
            state = "notice"
        elif last:
            if last <= now:
                state = "closed"
            elif r.get("required") and r["advance_passed"]:
                state = "follow"
            else:
                state = "open"
        elif invalid:
            state = "closed"
        else:
            recent = (r.get("issued") or "") >= (now.date() - timedelta(days=30)).isoformat()
            state = "check" if (posting >= today if posting else recent) else "closed"
        r["state"] = state
        r["reason"] = ("取り消し" if r["cancelled"] else "原文に不整合" if invalid else "提出期限を経過"
                       if last and last <= now else "掲載期間を経過" if posting and posting < today else "過去の掲載")
        # 手続きが複数あれば、まだ経過していない一番早いものを一覧の上部に出す。
        next_date = day
        if early and (not last or early <= last) and not r["advance_passed"]:
            next_date = r["before_date"]
            r["next_label"], r["next_time"] = r["advance_label"], r["before_time"]
        else:
            r["next_label"], r["next_time"] = r["due_label"], clock
        r["next_date"] = next_date
        if r.get("submission") and instant(r["submission"][:10], r["submission"][11:]) <= now:
            r["state"] = "closed"
            r["reason"] = "送付期限を経過"
        if r.get("submission"):
            send = instant(r["submission"][:10], r["submission"][11:])
            r["ends"] = send.isoformat()
            if (not early or r["advance_passed"] or send < early) and (not last or send <= last):
                r["next_date"], r["next_time"] = r["submission"][:10], r["submission"][11:]
                r["next_label"] = "提案書の送付"
        if r["state"] == "check":
            # 公開終了日がない場合は掲載日から30日経過までは期限未判明の欄。
            expires = posting or (date.fromisoformat(r["issued"]) + timedelta(days=30)).isoformat()
            r["ends"] = instant(expires, None).isoformat()
        r["search_end"] = r["ends"]
        if r.get("required") and r["starts"] and (not r["ends"] or r["starts"] < r["ends"]):
            r["search_end"] = r["starts"]
        groups[r["state"]].append(r)
    for key, rows in groups.items():
        if key in ("open", "follow"):
            rows.sort(key=lambda r: (r["next_date"], r["next_time"] or "00:00", r["name"]))
        else:
            rows.sort(key=lambda r: r.get("issued") or "", reverse=True)
    rows = sum(groups.values(), [])
    return dict(**groups, groups=GROUPS, rows=rows, total=len(rows),
                sanka=[r for r in rows if r.get("method") == "参加者確認公募"],
                orgs=Counter(r["org"] for r in rows).most_common(), cats=Counter(r["category"] for r in rows).most_common())


def fold_line(line):
    """iCalendar は文字の途中で切らずに75オクテット以内で折り返す。"""
    parts, chunk, size = [], "", 0
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > 75:
            parts.append(chunk)
            chunk, size = " ", 1
        chunk += ch
        size += width
    return "\r\n".join(parts + [chunk])


def write_calendars(proc, now, escape):
    # 推測を含む時刻や、原文に矛盾がある日付は保存対象にしない。
    def utc(t):
        return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    folder = config.DIST_DIR / "calendar"
    folder.mkdir(exist_ok=True)
    for r in proc["open"] + proc["follow"]:
        events = []
        if r.get("before_time") and not r.get("caution"):
            events.append(("advance", r["advance_label"], instant(r["before_date"], r["before_time"])))
        if r.get("submission"):
            events.append(("send", "提案書の送付", instant(r["submission"][:10], r["submission"][11:])))
        if r.get("deadline_time"):
            events.append(("due", r["due_label"], instant(r["deadline"], r["deadline_time"])))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//UCHU//procurement//JA", "CALSCALE:GREGORIAN"]
        if r.get("before_date") and not r.get("before_time") and r.get("required") and not r.get("caution") and not r["advance_passed"]:
            day = r["before_date"].replace("-", "")
            desc = r.get("note", "") + "\n" + (r.get("url") or config.SITE_BASE_URL + "/nyusatsu/")
            lines += ["BEGIN:VEVENT", f"UID:bid-{r['id']}-advance@{config.SITE_DOMAIN}", "DTSTAMP:" + utc(now),
                      "DTSTART;VALUE=DATE:" + day,
                      "SUMMARY:" + escape(r["advance_label"] + "期限（時刻の記載なし）｜" + r["name"]),
                      "DESCRIPTION:" + escape(desc), "URL:" + config.SITE_BASE_URL + "/nyusatsu/#bid-" + r["id"],
                      "TRANSP:TRANSPARENT", "END:VEVENT"]
        for suffix, label, st in events:
            if st <= now:
                continue
            desc = r["org"] + "。この時刻が期限です。変更や必要な先行手続きは公告で確認してください。\n"
            desc += r.get("note", "") + "\n" + (r.get("url") or config.SITE_BASE_URL + "/nyusatsu/")
            lines += ["BEGIN:VEVENT", f"UID:bid-{r['id']}-{suffix}@{config.SITE_DOMAIN}", "DTSTAMP:" + utc(now),
                      "DTSTART:" + utc(st), "SUMMARY:" + escape(label + "期限｜" + r["name"]),
                      "DESCRIPTION:" + escape(desc), "URL:" + config.SITE_BASE_URL + "/nyusatsu/#bid-" + r["id"],
                      "TRANSP:TRANSPARENT", "END:VEVENT"]
        if "BEGIN:VEVENT" in lines:
            r["calendar"] = "calendar/bid-" + r["id"] + ".ics"
            lines.append("END:VCALENDAR")
            (config.DIST_DIR / r["calendar"]).write_bytes(("\r\n".join(map(fold_line, lines)) + "\r\n").encode("utf-8"))
