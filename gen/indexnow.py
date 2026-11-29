"""IndexNow で、中身が変わったページだけを検索エンジン（Bing ほか）に知らせる。

毎回全部を送らない（旧サイトで「毎回全ページ更新」と送り続け、通知が当てにされなくなった）。
ページの本文から、毎回変わる部分（取得時刻・残り日数）を除いて比べ、変わったものだけ送る。
鍵は公開してよい値（IndexNow の仕様）。サイトの /<鍵>.txt に置く。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys

import requests

from . import config

STATE = config.DATA_DIR / "indexnow_state.json"


def _norm(html: str) -> str:
    html = re.sub(r'<p class="updated">.*?</p>', "", html, flags=re.S)
    html = re.sub(r'<p class="countdown"[^>]*>.*?</p>', "", html, flags=re.S)
    html = re.sub(r"\?v=[0-9a-f]+", "", html)
    return html


def main() -> int:
    key = (config.STATIC_DIR / "indexnow-key.txt").read_text().strip()
    sm = (config.DIST_DIR / "sitemap.xml").read_text(encoding="utf-8")
    urls = re.findall(r"<loc>(.*?)</loc>", sm)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    changed = []
    for u in urls:
        path = u[len(config.SITE_BASE_URL):].lstrip("/")
        f = config.DIST_DIR / path / "index.html" if (not path or path.endswith("/")) else config.DIST_DIR / path
        h = hashlib.sha1(_norm(f.read_text(encoding="utf-8")).encode()).hexdigest()
        if state.get(u) != h:
            changed.append(u)
            state[u] = h
    if not changed:
        print("indexnow: 変更なし")
        return 0
    body = {"host": config.SITE_DOMAIN, "key": key,
            "keyLocation": f"{config.SITE_BASE_URL}/{key}.txt", "urlList": changed}
    try:
        r = requests.post("https://api.indexnow.org/indexnow", json=body, timeout=30,
                          headers={"Content-Type": "application/json; charset=utf-8"})
        print(f"indexnow: {len(changed)}件 → HTTP {r.status_code}")
        ok = r.status_code in (200, 202)
    except Exception as e:  # noqa: BLE001
        print(f"indexnow: 失敗 {e}", file=sys.stderr)
        ok = False
    if ok:
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
