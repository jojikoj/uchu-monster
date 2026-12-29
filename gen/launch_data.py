"""予定と実績の両方にある同一の打ち上げを1件にする。"""
from __future__ import annotations

from datetime import datetime, timezone

FINAL = {"Success", "Failure", "Partial Failure"}


def unique_launches(records):
    """同じIDでは結果を優先。更新時刻と実績欄を次の判断材料にする。"""
    def priority(record):
        try:
            updated = datetime.fromisoformat(record["last_updated"].replace("Z", "+00:00"))
            stamp = (updated if updated.tzinfo else updated.replace(tzinfo=timezone.utc)).timestamp()
        except (KeyError, ValueError, AttributeError, OverflowError):
            stamp = 0
        return record.get("status") in FINAL, stamp, not record.get("upcoming")

    by_id = {}
    for record in records:
        lid = record.get("id")
        if lid and (lid not in by_id or priority(record) > priority(by_id[lid])):
            by_id[lid] = record
    return [dict(r, upcoming=False) if r.get("status") in FINAL else r for r in by_id.values()]
