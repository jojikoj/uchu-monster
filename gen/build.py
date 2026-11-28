"""サイトの生成（仮：公開準備中のページだけ）。中身はこの後に作り込む。"""
from __future__ import annotations

import shutil
from . import config


def main() -> int:
    d = config.DIST_DIR
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "index.html").write_text(
        '<!doctype html><html lang="ja"><head><meta charset="utf-8">'
        '<meta name="robots" content="noindex">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{config.SITE_NAME}</title></head><body style="font-family:sans-serif;padding:40px">'
        f'<p>{config.SITE_NAME}（{config.SITE_DOMAIN}）は公開の準備中です。</p></body></html>\n',
        encoding="utf-8")
    (d / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    (d / ".nojekyll").write_text("", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
