"""見学の申込期限と、旅行日を比べるための表示。予備期間は予定に混ぜない。"""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from .config import JST


def prepare(p: dict, now: datetime, label_date, label_time) -> None:
    info = p.get("viewing") or {}
    items = [info["deadline"]] if info.get("deadline") else []
    items += info.get("other_deadlines", [])
    p["visit_entries"] = []
    used = set()
    for i, item in enumerate(items):
        key = item.get("key", "")
        if (i and not key) or key in used or not re.fullmatch(r"[a-z0-9-]*", key):
            raise ValueError("見学期限の識別子が不正 " + p["slug"])
        used.add(key)
        stamp = item["end"]
        day_only = len(stamp) == 10
        if day_only:
            # 時刻が出ていない締切を23:59などと推測しない。表示切替だけ翌日0時。
            start = datetime.combine(date.fromisoformat(stamp), datetime.min.time(), JST)
            expires = start + timedelta(days=1)
        else:
            start = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if start.utcoffset() is None:
                raise ValueError("見学期限に時差の指定が必要 " + p["slug"])
            start = start.astimezone(JST)
            expires = start
        if p.get("ws") and start >= p["ws"]:
            raise ValueError("見学の締切を確認してください " + p["slug"])
        suffix = "-" + key if key else ""
        data = dict(item, dt=start, day_only=day_only, expires=expires.isoformat(),
                    when=label_date(start) + ("" if day_only else " " + label_time(start)),
                    passed=now >= expires, file=f"calendar/visit-{p['slug']}{suffix}.ics")
        p["visit_entries"].append(data)
        if i == 0:
            p["visit_due"] = data
    if p.get("ws") and p.get("we") and not (p["changed"] or p["past"]):
        p["flight_file"] = "calendar/launch-" + p["slug"] + ".ics"
    if p.get("reserve_from"):
        first = date.fromisoformat(p["reserve_from"])
        last = datetime.fromisoformat(p["reserve_until"]).astimezone(JST).date()
        if last < first or first <= p["ws"].astimezone(JST).date():
            raise ValueError("予備期間を確認してください " + p["slug"])
        p["reserve_last"] = last.isoformat()


def chart(jnext: list, sites: dict) -> dict | None:
    rows = [p for p in jnext if p.get("flight_file") and p.get("reserve_from")]
    if not rows:
        return None
    begin = min(p["ws"].astimezone(JST).date() for p in rows).replace(day=1)
    end = max(date.fromisoformat(p["reserve_last"]) for p in rows)
    end = end.replace(day=calendar.monthrange(end.year, end.month)[1])
    days = (end - begin).days + 1
    if days > 370:
        return None
    pos = lambda d: round((d - begin).days * 100 / days, 3)
    ticks = []
    month = begin
    while month <= end:
        ticks.append({"name": f"{month.month}月", "offset": pos(month)})
        month += timedelta(days=calendar.monthrange(month.year, month.month)[1])
    lines = []
    for p in rows:
        plan = p["ws"].astimezone(JST).date()
        first = date.fromisoformat(p["reserve_from"])
        last = date.fromisoformat(p["reserve_last"])
        lines.append(dict(p=p, name=sites[p["site"]]["name"], day=plan.isoformat(),
                          mark=round(pos(plan) + 50 / days, 3), left=pos(first), stop=pos(last + timedelta(days=1)),
                          label=f"{first.month}/{first.day}〜{last.month}/{last.day}"))
    return dict(ticks=ticks, lines=lines, years=str(begin.year) if begin.year == end.year else
                f"{begin.year}～{end.year}", begin=begin.isoformat(), end=end.isoformat())


def heading(s, nexts):
    years = sorted({p["ws"].astimezone(JST).year for p in nexts if p.get("flight_file")})
    if not years or s["slug"] != "tanegashima":
        return s["title"], s["h1"]
    note = str(years[0]) + "年" if len(years) == 1 else f"{years[0]}〜{years[-1]}年"
    return (f"種子島のロケット打ち上げ日程 {note}｜H3の見学場所・抽選・行き方",
            f"種子島のロケット打ち上げ　{note}の日程と見学方法")


def check_fares(s):
    fares = s.get("budget")
    if not fares:
        return
    if len(fares["lines"]) < 2:
        raise ValueError("比較する料金が足りません " + s["slug"])
    for record in fares["lines"]:
        if not all(type(record[k]) is int and record[k] > 0 for k in ("adult", "child")):
            raise ValueError("見学料金の設定を確認してください " + s["slug"])
        record["sample"] = record["adult"] * 2 + record["child"]
