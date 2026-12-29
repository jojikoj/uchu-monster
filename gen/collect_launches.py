"""打ち上げ予定・実績の収集（Launch Library 2）と、予定日時の変更の記録。

- data/launches.json        いまの予定（upcoming）と直近の実績（previous）
- data/launch_archive.json  一度でも見た打ち上げの最新の状態（過去の号機ページ用。消さない）
- data/launch_history.json  予定日時・確度・状態が変わった記録（延期の記録。消さない）
- data/status.json          収集の成否（失敗を黙って握りつぶさない）

取得に失敗したときは前回のデータを残す。空で上書きしない。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import requests

from . import config
from .launch_data import unique_launches


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(name: str, default):
    p = config.DATA_DIR / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _save(name: str, payload) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    (config.DATA_DIR / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _get(url: str) -> dict:
    r = requests.get(url, timeout=config.HTTP_TIMEOUT,
                     headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"})
    r.raise_for_status()
    return r.json()


def _urls(lst) -> list[dict]:
    out = []
    for v in lst or []:
        if isinstance(v, dict) and v.get("url"):
            out.append({"url": v["url"], "title": v.get("title") or "",
                        "source": v.get("source") or "", "type": ((v.get("type") or {}).get("name")
                                                                  if isinstance(v.get("type"), dict) else "")})
    return out


def normalize(l: dict, upcoming: bool) -> dict:
    provider = l.get("launch_service_provider") or {}
    pad = l.get("pad") or {}
    location = pad.get("location") or {}
    rocket = (l.get("rocket") or {}).get("configuration") or {}
    mission = l.get("mission") or {}
    orbit = (mission.get("orbit") or {}) if isinstance(mission, dict) else {}
    image = l.get("image")
    if isinstance(image, dict):
        image = image.get("image_url") or image.get("thumbnail_url")
    status = l.get("status") or {}
    return {
        "id": l.get("id"),
        "name": l.get("name", ""),
        "net": l.get("net"),
        "window_start": l.get("window_start"),
        "window_end": l.get("window_end"),
        "net_precision": (l.get("net_precision") or {}).get("name"),
        "status": status.get("abbrev") or status.get("name"),
        "status_name": status.get("name"),
        "fail_reason": l.get("failreason") or "",
        "provider": provider.get("name"),
        "provider_country": provider.get("country_code"),
        "rocket": rocket.get("full_name") or rocket.get("name"),
        "rocket_family": rocket.get("family"),
        "pad": pad.get("name"),
        "pad_lat": pad.get("latitude"),
        "pad_lon": pad.get("longitude"),
        "location": location.get("name"),
        "country": location.get("country_code"),
        "mission": mission.get("name"),
        "mission_type": mission.get("type"),
        "mission_description": (mission.get("description") or "")[:600],
        "orbit": orbit.get("name"),
        "image": image,
        "vid_urls": _urls(l.get("vidURLs")),
        "info_urls": _urls(l.get("infoURLs")),
        "upcoming": upcoming,
        "last_updated": l.get("last_updated"),
    }


def image_credits(prev_items: list[dict]) -> dict:
    """写真の撮影者・許諾を launch id ごとに返す。取れなかった分は前回の値を使う。"""
    out = {i["id"]: {k: i.get(k, "") for k in ("image_credit", "image_license", "image_license_url")}
           for i in prev_items if i.get("id") and "image_credit" in i}
    for url in (config.LL2_IMG_UPCOMING, config.LL2_IMG_PREVIOUS):
        try:
            data = _get(url)
        except Exception as e:  # noqa: BLE001  写真の表記が取れなくても予定の収集は止めない
            print(f"WARN image credits {e}", file=sys.stderr)
            continue
        for r in data.get("results", []):
            im = r.get("image")
            if r.get("id") and isinstance(im, dict):
                lic = im.get("license") or {}
                out[r["id"]] = {"image_credit": (im.get("credit") or "").strip(),
                                "image_license": (lic.get("name") or "").strip(),
                                "image_license_url": (lic.get("link") or "").strip()}
    return out


def record_history(history: dict, items: list[dict], seen_at: str) -> int:
    """予定日時・確度・状態が前回の記録から変わったものだけ追記する。追記した件数を返す。"""
    added = 0
    for it in items:
        lid = it.get("id")
        if not lid:
            continue
        rec = {"seen": seen_at, "net": it.get("net"), "precision": it.get("net_precision"),
               "status": it.get("status")}
        h = history.setdefault(lid, {"name": it.get("name"), "changes": []})
        h["name"] = it.get("name")
        last = h["changes"][-1] if h["changes"] else None
        if not last or (last["net"], last["precision"], last["status"]) != (
                rec["net"], rec["precision"], rec["status"]):
            h["changes"].append(rec)
            added += 1
    return added


def main() -> int:
    status = _load("status.json", {})
    errors = []
    fetched = {}
    for key, url, upcoming in (("upcoming", config.LL2_UPCOMING, True),
                               ("previous", config.LL2_PREVIOUS, False)):
        try:
            data = _get(url)
            fetched[key] = [normalize(r, upcoming) for r in data.get("results", [])]
        except Exception as e:  # noqa: BLE001  片方が落ちても、もう片方は活かす
            errors.append(f"{key}: {type(e).__name__}: {e}")
            print(f"FAIL launches[{key}] {e}", file=sys.stderr)

    prev = _load("launches.json", {"items": []})
    prev_up = [i for i in prev.get("items", []) if i.get("upcoming")]
    prev_past = [i for i in prev.get("items", []) if not i.get("upcoming")]
    up = fetched.get("upcoming", prev_up)
    past = fetched.get("previous", prev_past)
    now = _now()

    if fetched:
        items = sorted(up, key=lambda x: x.get("net") or "") + \
            sorted(past, key=lambda x: x.get("net") or "", reverse=True)
        items = unique_launches(items)
        credits = image_credits(prev.get("items", []))
        for it in items:
            it.update(credits.get(it.get("id"), {}))
        _save("launches.json", {"generated_at": now, "count": len(items), "items": items})

        archive = _load("launch_archive.json", {})
        for it in items:
            if it.get("id"):
                archive[it["id"]] = it
        _save("launch_archive.json", archive)

        history = _load("launch_history.json", {})
        n = record_history(history, items, now)
        _save("launch_history.json", history)
        print(f"launches: upcoming={len(up)} previous={len(past)} history+={n}")

    status["launches"] = {
        "checked_at": now,
        "ok": not errors,
        "errors": errors,
        "last_success": now if fetched else (status.get("launches") or {}).get("last_success"),
    }
    _save("status.json", status)
    # 両方とも取れなかったときだけ失敗で返す（Actions の画面で赤になる）
    return 0 if fetched else 1


if __name__ == "__main__":
    sys.exit(main())
