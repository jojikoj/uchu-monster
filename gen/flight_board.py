"""日本時間の予定表。予定時刻、実施可能な時間帯、取得時点の結果を区別する。"""
from __future__ import annotations

from datetime import datetime, timedelta
import re
from urllib.parse import urlsplit

from .config import JST
from .launch_data import FINAL

WEEK = "月火水木金土日"


def moment(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(JST) if dt.tzinfo else None
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None


def clock(value, seconds=False):
    return f"{value.hour}:{value.minute:02d}" + (f":{value.second:02d}" if seconds else "")


def month_day(dt):
    return f"{dt.month}/{dt.day}（{WEEK[dt.weekday()]}）"


def external(entry):
    """表示するホスト名は登録名ではなく実際のリンク先を使う。"""
    url = entry.get("url") if isinstance(entry, dict) else None
    if not isinstance(url, str) or re.search(r"[\s\\\x00-\x1f]", url):
        return
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.username is not None or not parts.hostname or parts.port not in (443, None):
            return
    except ValueError:
        return
    return dict(url=url, host=parts.hostname.removeprefix("www."), kind=str(entry.get("type") or ""),
                title=str(entry.get("title") or "")[:105])


def streams(item):
    links = []
    # 非公式や転載（Unofficial、Re-stream）を「公式」として載せない。
    for source in item.get("vid_urls") or []:
        link = external(source)
        if not link:
            continue
        link["official"] = link["kind"] == "Official Webcast"
        link["label"] = {"Official Webcast": "公式配信", "Unofficial Re-stream": "非公式の再配信",
                         "Unofficial Webcast": "非公式配信"}.get(link["kind"], "その他の配信")
        links.append(link)
    seen, out = set(), []
    for link in sorted(links, key=lambda link: not link["official"]):
        if link["url"] in seen:
            continue
        seen.add(link["url"])
        out.append(link)
    counts = {}
    for v in out:
        key = (v["label"], v["host"])
        counts[key] = counts.get(key, 0) + 1
        if counts[key] > 1:
            v["label"] += f" {counts[key]}"
    return out


def revisions(item, archive):
    """日付の精度が異なる古い記録を一律に分単位の変更として扱わない。"""
    rows = []
    if item.get("page"):
        return rows  # 日本の号機は専用ページで出典と対にする
    for c in archive.get(item["id"], {}).get("changes", []):
        at, seen = moment(c.get("net")), moment(c.get("seen"))
        precision = c.get("precision")
        if not at or not seen or precision not in ("Minute", "Second", "Hour", "Day"):
            continue
        label = "時刻未定"
        if precision == "Hour":
            label = f"{at.hour}時台"
        elif precision != "Day" and not (at.hour == 9 and not at.minute and not at.second and c.get("status") in ("TBD", "TBC")):
            label = clock(at, precision == "Second" and at.second > 0)
        when = f"{at.year}/{at.month}/{at.day} {label}"
        if not rows or rows[-1]["when"] != when:
            rows.append(dict(seen=f"{seen.month}/{seen.day} {clock(seen)}", when=when,
                             stamp=seen.isoformat()))
    return rows[-6:] if len(rows) > 1 else []


def add_context(item, history, now):
    videos = streams(item)
    item["vid_urls"] = videos if item["upcoming"] else []
    item["official_stream"] = next((v for v in videos if v["official"]), None)
    item["source_url"] = next((l for l in map(external, item.get("info_urls") or [])
                               if l and l["kind"] == "Official Page"), None)
    item["past_times"] = []
    if not item.get("dated") or not item.get("dt"):
        return
    net = item["dt"].astimezone(JST)
    item["day"] = net.date().isoformat()
    item["day_label"] = month_day(net)
    item["short_name"] = item["rocket_name"].split("（")[0]
    if item.get("page") and item.get("official_time"):
        item["display_time"] = item["official_time"]
    elif item.get("time_tbd"):
        item["display_time"] = "時刻未定"
    elif item.get("net_precision") == "Hour":
        item["display_time"] = f"{net.hour}時台"
    else:
        seconds = item.get("net_precision") == "Second" and net.second > 0
        item["display_time"] = clock(net, seconds)
        if seconds:
            item["when"] = f"{net.year}年{net.month}月{net.day}日（{WEEK[net.weekday()]}） {item['display_time']}"
    if not item["upcoming"]:
        return
    item["past_times"] = revisions(item, history)
    if item.get("time_tbd") or item.get("net_precision") not in ("Minute", "Second"):
        return
    begin, end = moment(item.get("window_start")), moment(item.get("window_end"))
    if begin and end and begin <= net < end:
        item["until"] = end.isoformat()
        if not item.get("official_time"):
            rest = "" if end.date() == begin.date() else f"{end.month}/{end.day} "
            prefix = "" if net.date() == begin.date() else f"{begin.month}/{begin.day} "
            item["window_text"] = f"{prefix}{clock(begin, bool(begin.second))}〜{rest}{clock(end, bool(end.second))}"
    if item.get("change_warning") or item.get("status") in ("Hold", "In Flight"):
        return
    item["target"] = net.isoformat()
    passed = now > end if item.get("until") else now >= net
    if passed:
        item["awaiting"] = True
    elif item.get("page"):
        item["single_ics"] = f"calendar/launch-{item['page']}.ics"
    elif re.fullmatch("[a-zA-Z0-9-]{1,80}", item["id"]):
        item["single_ics"] = "calendar/world-" + item["id"] + ".ics"


def prepare(dated, undated, results, history, now):
    for x in dated + undated + results:
        add_context(x, history, now)
    day = now.astimezone(JST).date()
    entries = dated + results
    days = []
    for i in range(7):
        dt = day + timedelta(days=i)
        count = sum(x.get("day") == dt.isoformat() for x in entries)
        days.append(dict(date=dt.isoformat(), label=month_day(dt), count=count))
    data = [dict(date=x["day"], result=x["status"] in FINAL) for x in entries if x.get("day")]
    return dict(today=day.isoformat(), label=f"{day.year}年{day.month}月{day.day}日（{WEEK[day.weekday()]}）",
                days=days, data=data, done=[x for x in results if x.get("day") == day.isoformat()],
                plans=[x for x in dated if x.get("day") == day.isoformat()],
                week=[x for x in dated if days[0]["date"] <= x["day"] <= days[-1]["date"]])
