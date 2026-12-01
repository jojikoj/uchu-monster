"""新サイトの設定。

旧 uchuchu.tech の反省（2026-11-28 調査）から決めた条件:
  - Google に見せるのは、自前で中身を足したページだけ。ページ送り・機械翻訳・写しは作らない。
  - 日本語だけ。英語版は作らない（日本の読者のためのサイト）。
  - 運用中の従量課金ゼロ。収集は無料の公開APIだけ。文章のAI量産はしない。
  - Mac に頼らず GitHub Actions で毎日更新する（停電・Macの電源断で止まらない）。
"""
from __future__ import annotations

import os
from datetime import timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CONTENT_DIR = ROOT / "content"
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
DIST_DIR = ROOT / "dist"

JST = timezone(timedelta(hours=9), "JST")

# ドメイン uchu.monster（2026-11-29 小嶋さんがムームードメインで取得・DNS はムームーDNS）。サイト名は UCHU。
SITE_BASE_URL = os.environ.get("SITE_BASE_URL", "https://uchu.monster").rstrip("/")
SITE_DOMAIN = os.environ.get("SITE_DOMAIN", "uchu.monster")
SITE_NAME = os.environ.get("SITE_NAME", "UCHU")

# GA4 は新サイト専用のプロパティを作ってから入れる。空のあいだはタグを出さない。
GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "G-9DVNJ6BMFE")  # 2026-11-29 mini で作成（プロパティ「UCHU（uchu.monster）」）
# 検索エンジンの所有権確認用（値が来たら入れる。空なら出さない）
GOOGLE_SITE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "")
BING_MSVALIDATE = os.environ.get("BING_MSVALIDATE", "718C5ECC89904D3E06AE85EA7FBA31D6")

COMPANY_NAME = "株式会社TOE"
COMPANY_URL = "https://gtoe.info/"

HTTP_TIMEOUT = 30
USER_AGENT = "Mozilla/5.0 (compatible; UchUchU-collector/2.0; +https://gtoe.info/)"

# Launch Library 2（The Space Devs）。無料枠は1時間15回まで。1回の収集で2回だけ叩く。
LL2_BASE = "https://ll.thespacedevs.com/2.2.0"
LL2_UPCOMING = LL2_BASE + "/launch/upcoming/?limit=100&mode=detailed"
LL2_PREVIOUS = LL2_BASE + "/launch/previous/?limit=100&mode=detailed"
# 写真の撮影者・許諾（2.2.0 には無い）。2.3.0 の軽い一覧から id で突き合わせる
LL2_IMG_UPCOMING = "https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=100&mode=list"
LL2_IMG_PREVIOUS = "https://ll.thespacedevs.com/2.3.0/launches/previous/?limit=100&mode=list"

# 官公需情報ポータル（中小企業庁）。中間証明書を正しく送らないため、正しい鎖を同梱して検証する。
KKJ_API = "https://www.kkj.go.jp/api/"
KKJ_CA_BUNDLE = Path(__file__).resolve().parent / "kkj-chain.pem"

# JAXA 契約・調達情報（Shift_JIS の静的ページ）
JAXA_COMPE = "https://stage.tksc.jaxa.jp/compe/"
