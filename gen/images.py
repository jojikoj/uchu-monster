"""打ち上げの写真を取り込み、軽い WebP にして公開物（dist/img/l/）に置く。

- 写真は Launch Library 2 に登録されている、そのロケット（同じ型）の写真。撮影者・許諾は
  collect_launches が 2.3.0 から取った image_credit / image_license を表示する。
- 元の画像は数MBの PNG もあるので、そのまま貼らない。横800pxの WebP にする。
- 変換したものは .imgcache/ に残し、次からは取りに行かない（GitHub Actions は actions/cache で持ち越す）。
- 取れなかった画像は写真なしで出す（ページは止めない）。
"""
from __future__ import annotations

import hashlib
import io
import shutil
import time
from pathlib import Path

import requests
from PIL import Image

from . import config

CACHE = config.ROOT / ".imgcache"
OUT = "img/l"
WIDTH = 800
MAX_NEW = 150   # 1回の生成で新しく取りに行く上限（相手先に負荷をかけない）


class Images:
    def __init__(self, dist: Path) -> None:
        self.dist = dist
        self.new = 0
        self.done: dict[str, dict | None] = {}
        CACHE.mkdir(exist_ok=True)
        (dist / OUT).mkdir(parents=True, exist_ok=True)

    def get(self, url: str | None) -> dict | None:
        if not url or not url.startswith("https://"):
            return None
        if url in self.done:
            return self.done[url]
        name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".webp"
        cached = CACHE / name
        failed = CACHE / (name + ".fail")
        # 失敗の印は3日で消す（相手先の一時的な不調で、ずっと写真なしにならないように）
        if failed.exists() and time.time() - failed.stat().st_mtime > 3 * 86400:
            failed.unlink()
        if not cached.exists() and not failed.exists() and self.new < MAX_NEW:
            self.new += 1
            try:
                r = requests.get(url, timeout=25, headers={"User-Agent": config.USER_AGENT})
                r.raise_for_status()
                im = Image.open(io.BytesIO(r.content))
                im = im.convert("RGB")
                if im.width > WIDTH:
                    im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
                im.save(cached, "WEBP", quality=74, method=5)
            except Exception as e:  # noqa: BLE001  1枚取れなくてもページは出す
                print(f"写真の取り込みに失敗（写真なしで出す）: {url} {type(e).__name__}: {e}")
                failed.write_text(str(e)[:200])
        res = None
        if cached.exists():
            dst = self.dist / OUT / name
            if not dst.exists():
                shutil.copyfile(cached, dst)
            with Image.open(cached) as im:
                w, h = im.size
                bg = ""
                if h > w:
                    # 縦長の写真は全体を見せる。左右の余りは、写真の左右の端の平均の色で埋める（継ぎ目を出さない）
                    rgb = im.convert("RGB")
                    edge = max(2, w // 16)
                    cols = [rgb.crop((0, 0, edge, h)), rgb.crop((w - edge, 0, w, h))]
                    px = [c.resize((1, 1), Image.BOX).getpixel((0, 0)) for c in cols]
                    bg = "#%02x%02x%02x" % tuple(sum(v[i] for v in px) // 2 for i in range(3))
            res = {"src": f"/{OUT}/{name}", "w": w, "h": h, "bg": bg}
        self.done[url] = res
        return res
