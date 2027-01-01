"""入札の取得状況。取得を試した時刻と、正常なデータを取得した時刻を区別する。"""
from __future__ import annotations

from datetime import datetime, timedelta

from .config import JST


NAMES = {"jaxa": "JAXA 契約・調達情報", "kkj": "官公需情報ポータル"}


def source_history(state: dict, items: dict) -> dict:
    """移行時は公告側の実際の取得記録を使う。失敗回の checked_at を成功扱いしない。"""
    def previous(key):
        saved = (state.get("sources") or {}).get(key)
        if saved:
            return saved
        errors = [err for err in state.get("errors", []) if err.startswith(key)]
        found = max((v.get("last_seen") or "" for v in items.values() if v["source"] == key), default="")
        ok = not errors and (state.get("ok") or state.get(key, 0) > 0)
        return {"ok": bool(ok), "last_success": found or None}
    return {key: previous(key) for key in NAMES}


def record(previous: dict, now: str, jaxa_errors: list, kkj_errors: list) -> dict:
    return {k: {"ok": not errors,
                "last_success": previous[k].get("last_success") if errors else now}
            for k, errors in [("jaxa", jaxa_errors), ("kkj", kkj_errors)]}


def summarize(status: dict, items: dict, now: datetime) -> dict:
    state = source_history(status.get("procurement") or {}, items)
    rows, stale = [], []
    for key, name in NAMES.items():
        value = state[key].get("last_success")
        try:
            dt = datetime.fromisoformat((value or "").replace("Z", "+00:00"))
            if not dt.tzinfo:
                dt = None
        except ValueError:
            dt = None
        # データファイルが更新されない場合も「正常」と表示し続けない。
        recent = dt and timedelta(0) <= now - dt < timedelta(hours=24)
        healthy = bool(state[key].get("ok") and recent)
        row = dict(key=key, title=name, ok=healthy,
                   label=dt.astimezone(JST).strftime("%Y/%m/%d %H:%M") if dt else "取得日時不明",
                   timestamp=dt.astimezone(JST).isoformat() if dt else None)
        # 中小企業庁のポータルが掲示した休止期間だけ表示。復旧時には即座に消す。
        if (key == "kkj" and not healthy
                and "2026-12-30" <= now.astimezone(JST).date().isoformat() <= "2027-01-03"):
            row["maintenance"] = "公式のメンテナンス期間は12月30日〜1月3日です。"
        rows.append(row)
        if not healthy:
            stale.append(row)
    return dict(rows=rows, stale=stale, xml_ok=not any(r["key"] == "kkj" for r in stale))
