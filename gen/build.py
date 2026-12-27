"""UCHU（uchu.monster）のサイト生成。

作るページは、うちが中身を足したものだけ（旧 uchuchu.tech の反省。HANDOFF 2026-11-29）。
  /                     トップ（次の日本の打ち上げ・今週の世界の打ち上げ・受付中の公募）
  /launches/            ロケット打ち上げ予定（日本時間）。世界の予定を1枚に（ページ送りなし）
  /launches/japan/      日本のロケット打ち上げ予定と、これまでの打ち上げ実績
  /launches/<号機>/      日本の号機ごとのページ（公式発表と照合した日時・見学・中継・延期の記録）
  /kengaku/             ロケット打ち上げの見学ガイド（3射場）
  /kengaku/<射場>/       射場ごとの見学ガイド（見学場・駐車場・号機ごとの決まり）
  /nyusatsu/            宇宙関連の入札・公募（JAXA の参加者確認公募ほか）
  /about/               運営者・編集方針
  /calendar/*.ics       カレンダー配信

公開前の検査（gen/check.py）に落ちたら公開しない。
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import config
from .images import Images
from .names import MISSION_TYPE_JA, PROVIDERS_JA, SITES_JA

JST = config.JST
WD = "月火水木金土日"

# Launch Library 2 の状態の定義（LL2 の説明による）
#   Go  = 公式・信頼できる情報で日時が決まっている
#   TBC = 公式発表を待っているが、日付はほぼ分かっている
#   TBD = 確かでない情報からの見込み（この日より前には打ち上げない、という意味の日付）
STATUS_JA = {"Go": ("確定", "go"), "TBC": ("暫定", "tbc"), "TBD": ("未定", "tbd"),
             "Hold": ("保留", "tbd"), "In Flight": ("飛行中", "go"),
             "Success": ("成功", "success"), "Failure": ("失敗", "failure"),
             "Partial Failure": ("一部失敗", "failure")}


# --- 読み込み -------------------------------------------------------------
def _label_tables(markup: str) -> str:
    """Markdown の表の列見出しを、スマホ向けに各セルの属性にも入れる。"""
    def label_table(match):
        table = match.group()
        headings = re.findall(r"<th\b[^>]*>(.*?)</th>", table, re.S)
        if not headings:
            return table
        labels = [html_lib.escape(html_lib.unescape(re.sub(r"<[^>]*>", "", h))) for h in headings]
        def label_row(row):
            columns = iter(labels)
            return re.sub(r"<td\b", lambda _: f'<td data-label="{next(columns, "")}"', row.group())
        return re.sub(r"<tr\b[^>]*>.*?</tr>", label_row, table, flags=re.S)
    return re.sub(r"<table\b[^>]*>.*?</table>", label_table, markup, flags=re.S)


def load(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def parse_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


# --- 日時の表示 -----------------------------------------------------------
def jst_date(dt: datetime) -> str:
    d = dt.astimezone(JST)
    return f"{d.year}年{d.month}月{d.day}日（{WD[d.weekday()]}）"


def jst_time(dt: datetime) -> str:
    d = dt.astimezone(JST)
    return f"{d.hour}:{d.minute:02d}"


def fuzzy_label(dt: datetime, precision: str | None) -> str | None:
    """日付まで決まっていない予定の表示。日付まで決まっていれば None。

    LL2 は「2027年内」の予定を 2027-12-31 で返す。精度を見ずに出すと、年内の予定を
    12月31日の打ち上げとして載せてしまう（旧サイトで 2026-11-28 に見つかった誤り）。
    """
    pr = (precision or "").strip()
    y, m = dt.year, dt.month
    if pr in ("", "Minute", "Second", "Hour", "Day"):
        return None
    if pr == "Week":
        d = dt.astimezone(JST)
        return f"{d.year}年{d.month}月{d.day}日の週（日付未定）"
    if pr == "Month":
        return f"{y}年{m}月（日付未定）"
    if "Quarter" in pr:
        try:
            q = int(pr.split()[-1])
        except ValueError:
            q = (m - 1) // 3 + 1
        return f"{y}年{3*q-2}〜{3*q}月（日付未定）"
    if "Half" in pr:
        try:
            h = int(pr.split()[-1])
        except ValueError:
            h = 1 if m <= 6 else 2
        return f"{y}年前半（1〜6月・日付未定）" if h == 1 else f"{y}年後半（7〜12月・日付未定）"
    if "Year" in pr:
        return f"{y}年内（日付未定）"
    return None


ROCKET_JA = [
    (r"^Falcon 9", "ファルコン9"), (r"^Falcon Heavy", "ファルコン・ヘビー"), (r"^Starship", "スターシップ"),
    (r"^Electron", "エレクトロン"), (r"^Neutron", "ニュートロン"), (r"^New Glenn", "ニュー・グレン"),
    (r"^Vulcan", "バルカン"), (r"^Atlas V", "アトラスV"), (r"^Ariane 6", "アリアン6"), (r"^Vega", "ベガ"),
    (r"^Soyuz", "ソユーズ"), (r"^Proton", "プロトン"), (r"^Angara", "アンガラ"),
    (r"^Kuaizhou[- ](\S+)", "快舟{0}号"), (r"^Long March (\d+)([A-Z]?)", "長征{0}号{1}"),
    (r"^Firefly Alpha", "ファイアフライ・アルファ"), (r"^Minotaur", "ミノタウロス"), (r"^Antares", "アンタレス"),
]


def rocket_ja(name: str) -> str:
    for pat, ja in ROCKET_JA:
        m = re.match(pat, name or "")
        if m:
            return f"{ja.format(*m.groups())}（{name}）"
    return name or ""


def site_ja(location: str | None) -> tuple[str, str]:
    if not location:
        return "", ""
    if location in SITES_JA:
        slug, ja = SITES_JA[location]
        return slug, ja
    return "", location


def prepare_launch(it: dict, now: datetime) -> dict:
    it = dict(it)
    dt = parse_iso(it.get("net"))
    it["dt"] = dt
    status = it.get("status") or ""
    upcoming = bool(it.get("upcoming"))
    # 予定時刻を2日過ぎても「予定」のままのものは、元データが更新されていないだけ。
    if upcoming and dt and now - dt > timedelta(days=2):
        upcoming = False
        it["stale"] = True
    it["upcoming"] = upcoming
    label, cls = STATUS_JA.get(status, (status or "不明", "tbd"))
    it["status_label"], it["status_class"] = label, cls
    fz = fuzzy_label(dt, it.get("net_precision")) if (dt and upcoming) else None
    it["fuzzy"] = fz
    # 日付だけ決まっていて時刻が決まっていない（00:00 UTC で入ってくる）
    time_tbd = bool(dt and not fz and upcoming and dt.hour == 0 and dt.minute == 0
                    and status in ("TBD", "TBC"))
    if dt is None:
        it["when"] = "日時未定"
    elif fz:
        it["when"] = fz
    elif time_tbd or it.get("net_precision") == "Day":
        it["when"] = jst_date(dt) + "　時刻未定"
    else:
        it["when"] = f"{jst_date(dt)} {jst_time(dt)}"
    it["dated"] = bool(dt and not fz)
    it["is_today"] = bool(dt and not fz and upcoming and dt.astimezone(JST).date() == now.astimezone(JST).date())
    it["provider_ja"] = PROVIDERS_JA.get(it.get("provider") or "", it.get("provider") or "")
    it["site_slug"], it["site_ja"] = site_ja(it.get("location"))
    mission = it.get("mission") or ""
    it["mission_ja"] = ("搭載物は未定・未公表" if (mission in ("Unknown Payload", "") or "TBD" in mission
                                              or "Unknown" in mission) else mission)
    it["mission_type_ja"] = MISSION_TYPE_JA.get(it.get("mission_type") or "", it.get("mission_type") or "")
    it["rocket_name"] = rocket_ja((it.get("name") or "").split(" | ")[0])
    it["md"] = f"{dt.astimezone(JST).month}/{dt.astimezone(JST).day}" if dt else ""
    it["page"] = None
    it["time_tbd"] = time_tbd
    it["is_japan"] = "JPN" in (it.get("country"), it.get("provider_country"))
    return it


# --- 日本の号機ページ -----------------------------------------------------
def match_ll2(page: dict, launches: list[dict]) -> dict | None:
    key = page.get("ll2_match")
    after = parse_iso((page.get("ll2_after") or "") + "T00:00:00+00:00") if page.get("ll2_after") else None
    for it in launches:
        if key and key in (it.get("name") or ""):
            if after and (not it.get("dt") or it["dt"] < after):
                continue
            return it
    return None


def history_rows(history: dict, lid: str | None) -> list[dict]:
    if not lid or lid not in history:
        return []
    rows = []
    for c in history[lid]["changes"]:
        seen = parse_iso(c["seen"])
        dt = parse_iso(c.get("net"))
        fz = fuzzy_label(dt, c.get("precision")) if dt else None
        tbd = bool(dt and dt.hour == 0 and dt.minute == 0 and c.get("precision") in (None, "Day")
                   and c.get("status") in ("TBD", "TBC", None))
        if dt is None:
            when = "日時未定"
        elif fz:
            when = fz
        elif tbd:
            when = f"{jst_date(dt)}　時刻未定"
        else:
            when = f"{jst_date(dt)} {jst_time(dt)}"
        rows.append({"seen": jst_date(seen) if seen else "", "when": when,
                     "status": STATUS_JA.get(c.get("status") or "", (c.get("status") or "", ""))[0]})
    return rows


def prepare_japan_page(p: dict, launches: list[dict], history: dict, now: datetime) -> dict:
    p = dict(p)
    ws, we = parse_iso(p.get("window_start")), parse_iso(p.get("window_end"))
    p["ws"], p["we"] = ws, we
    if ws:
        p["when_date"] = jst_date(ws)
        p["when_time"] = f"{jst_time(ws)}〜{jst_time(we)}" if we else jst_time(ws)
        p["when"] = f"{p['when_date']} {p['when_time']}"
        p["days_left"] = (ws.astimezone(JST).date() - now.astimezone(JST).date()).days
    ll2 = match_ll2(p, launches)
    p["ll2"] = ll2
    p["history"] = history_rows(history, ll2.get("id") if ll2 else None)
    # 6時間で機械的に「過去」にしない（延期のときに、いちばん見られる時期にページが一覧から消えるため）。
    # 結果が出たか、取り込みデータが無いまま予備期間を過ぎたときだけ過去にする。
    launched = bool(ll2 and not ll2.get("upcoming") and ll2.get("status") in ("Success", "Failure", "Partial Failure"))
    p["past"] = launched or bool(not ll2 and ws and now > (we or ws) + timedelta(days=2))
    p["state_label"], p["state_class"] = "公式発表の予定日", "go"
    # 公式の日時は手で載せている。延期のときに手直しが遅れても読者を古い日時のまま
    # 出かけさせないよう、取り込みデータの日時が公式と30分以上ずれたら、目立つ注意を出す。
    p["changed"] = False
    if ll2 and ws and ll2.get("dt") and ll2.get("upcoming"):
        lt = ll2["dt"]
        inside = we and ws <= lt <= we
        if not inside and abs((lt - ws).total_seconds()) > 1800:
            p["changed"] = True
            p["state_label"], p["state_class"] = "変更の可能性あり（公式発表を確認中）", "tbc"
            p["changed_note"] = (f"取り込んでいる打ち上げ予定のデータ（Launch Library 2）では、予定が「{ll2['when']}」に"
                                 f"変わっています。公式の発表を確かめて、このページを直します。出かける前に、下の"
                                 f"「延期・変更の知らせはどこに出るか」の公式ページを必ず見てください。")
    p["launched"] = launched
    if launched:
        p["result_label"], p["result_class"] = STATUS_JA[ll2["status"]]
        p["state_label"], p["state_class"] = f"打ち上げ済み（{p['result_label']}）", p["result_class"]
    return p


# --- 入札・公募 -----------------------------------------------------------
CATEGORY_RULES = [
    ("衛星データの利用", ("衛星データ", "衛星画像", "SAR衛星", "衛星を用いた", "人工衛星からの取得データ", "衛星AIS", "光学衛星データ", "高解像度衛星")),
    ("工事", ("工事", "修繕", "改修工事", "新築")),
    ("調査・検討", ("調査", "概念検討", "概念設計", "検討", "研究支援")),
    ("製造・装置・試験", ("製造", "装置", "機器", "設備", "試験", "チャンバー", "電源", "マグネット", "電磁石", "ビームコース", "イオン源", "発信機", "ラジエータ", "実証機", "模擬装置", "搭載")),
    ("システム・IT", ("システム", "サーバ", "計算機", "ソフトウェア", "ネットワーク", "スーパーコンピュータ", "情報", "データ交換", "勤怠", "クラウド", "大規模言語モデル")),
]


def categorize(name: str) -> str:
    # 「衛星データ通信装置…買入」のように、物を買う案件は先に装置として扱う
    if any(w in name for w in ("買入", "購入", "調達")) and any(w in name for w in ("装置", "機器", "電源", "チャンバー", "発信機")):
        return "製造・装置・試験"
    for cat, words in CATEGORY_RULES:
        if any(w in name for w in words):
            return cat
    return "その他（役務・委託など）"


def prepare_procurement(items: dict, now: datetime) -> dict:
    today = now.astimezone(JST).date().isoformat()
    # 官公需ポータルには、同じ案件の「質問回答書」「入札公告の取消」が別の行で入ってくる。
    # 一覧には載せず、取消があった案件は「取り消し」として締切済みに回す。
    code_re = re.compile(r"[（(](RE-\d+)[）)]")
    cancelled = {m.group(1) for it in items.values() if "取消" in it["name"]
                 for m in [code_re.search(it["name"])] if m}
    rows = []
    for it in items.values():
        if "質問回答" in it["name"] or "取消" in it["name"]:
            continue
        it = dict(it)
        m = code_re.search(it["name"])
        it["cancelled"] = bool(m and m.group(1) in cancelled)
        it["category"] = categorize(it["name"])
        it["issued_label"] = it.get("issued", "")
        d = it.get("deadline")
        pm = re.search(r"掲載期間[：:]?\s*\d{4}年\d+月\d+日\s*[～〜~]\s*(\d{4})年(\d+)月(\d+)日", it["name"] + it.get("summary", ""))
        it["posting_end"] = f"{int(pm.group(1)):04d}-{int(pm.group(2)):02d}-{int(pm.group(3)):02d}" if pm else None
        if it["cancelled"]:
            it["state"] = "closed"
        elif d:
            it["state"] = "open" if d >= today else "closed"
        else:
            # 締切が読めないものは、掲載から30日以内を「受付中の可能性」として扱い、公告で確認するよう出す
            iss = it.get("issued") or "0000-00-00"
            recent = iss >= (now.astimezone(JST).date() - timedelta(days=30)).isoformat()
            it["state"] = "check" if (recent or (it["posting_end"] and it["posting_end"] >= today)) else "closed"
        rows.append(it)
    rows.sort(key=lambda x: (x.get("deadline") or "9999", x.get("issued") or ""), reverse=False)
    open_ = [r for r in rows if r["state"] == "open"]
    check = sorted([r for r in rows if r["state"] == "check"], key=lambda x: x.get("issued") or "", reverse=True)
    closed = sorted([r for r in rows if r["state"] == "closed"], key=lambda x: x.get("issued") or "", reverse=True)
    sanka = sorted([r for r in rows if r.get("method") == "参加者確認公募"], key=lambda x: x.get("issued") or "", reverse=True)
    cats: dict[str, int] = {}
    for r in rows:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    orgs: dict[str, int] = {}
    for r in rows:
        orgs[r["org"]] = orgs.get(r["org"], 0) + 1
    return {"open": open_, "check": check, "closed": closed[:80], "closed_total": len(closed),
            "sanka": sanka, "total": len(rows), "cats": sorted(cats.items(), key=lambda x: -x[1]),
            "orgs": sorted(orgs.items(), key=lambda x: -x[1])[:12]}


# --- 出力 -----------------------------------------------------------------
class Site:
    def __init__(self) -> None:
        self.now = datetime.now(timezone.utc)
        self.env = Environment(loader=FileSystemLoader(str(config.TEMPLATES_DIR)),
                               autoescape=select_autoescape(["html", "xml"]),
                               trim_blocks=True, lstrip_blocks=True)
        # 見出しの短い（…）を途中で折らない（スマホで「日本時／間」と割れていた）
        from markupsafe import Markup, escape

        def nobr_paren(text: str) -> Markup:
            out = re.sub(r"（[^（）]{1,8}）", lambda m: f'<span class="nobr">{m.group(0)}</span>', str(escape(text)))
            return Markup(out)
        self.env.filters["nobr"] = nobr_paren
        self.pages: list[dict] = []   # sitemap 用
        self.lm_path = config.DATA_DIR / "lastmod_state.json"
        self.lm = json.loads(self.lm_path.read_text()) if self.lm_path.exists() else {}
        css = (config.STATIC_DIR / "site.css").read_bytes() + (config.STATIC_DIR / "site.js").read_bytes()
        self.asset_v = hashlib.sha1(css).hexdigest()[:8]

    def url(self, path: str) -> str:
        return f"{config.SITE_BASE_URL}/{path}"

    def render(self, tpl: str, path: str, *, title: str, description: str, h1: str,
               crumbs: list[tuple[str, str]] | None = None, jsonld: list[dict] | None = None,
               lastmod: str | None = None, sitemap: bool = True, **ctx) -> None:
        depth = path.count("/") if path else 0
        canonical = self.url(path)
        crumbs = crumbs or []
        ld = list(jsonld or [])
        if crumbs:
            ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList",
                       "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n,
                                            "item": self.url(u)} for i, (n, u) in enumerate(crumbs)]})
        html = self.env.get_template(tpl).render(
            site_name=config.SITE_NAME, base=config.SITE_BASE_URL, path=path, canonical=canonical,
            title=title, description=description, h1=h1, crumbs=crumbs,
            jsonld=[json.dumps(x, ensure_ascii=False) for x in ld], ga_id=(config.GA_MEASUREMENT_ID if config.SITE_BASE_URL == "https://" + config.SITE_DOMAIN else ""),
            gsv=config.GOOGLE_SITE_VERIFICATION if not path else "", bingv=config.BING_MSVALIDATE if not path else "",
            asset_v=self.asset_v, built=jst_date(self.now) + " " + jst_time(self.now),
            company=config.COMPANY_NAME, company_url=config.COMPANY_URL,
            has_kigyo=getattr(self, "has_kigyo", False), has_guides=getattr(self, "has_guides", False), **ctx)
        out = config.DIST_DIR / path / "index.html" if path else config.DIST_DIR / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        if sitemap:
            # 時間で変わるだけの部分（残り時間・今日の日付・取得時刻）は、更新日の判定に入れない
            norm = re.sub(r'<p class="updated">.*?</p>|<(p|span) class="[^"]*countdown[^"]*"[^>]*>.*?</(?:p|span)>'
                          r'|<span class="today-date">.*?</span>|\?v=[0-9a-f]+', "", html, flags=re.S)
            h = hashlib.sha1(norm.encode()).hexdigest()
            today = self.now.astimezone(JST).date().isoformat()
            rec = self.lm.get(canonical)
            if not rec or rec["hash"] != h:
                rec = {"hash": h, "date": today}
                self.lm[canonical] = rec
            self.pages.append({"loc": canonical, "lastmod": rec["date"]})

    # ------------------------------------------------------------------
    def build(self) -> None:
        d = config.DIST_DIR
        self.has_kigyo = bool(load(config.CONTENT_DIR / "companies.json", {"companies": []})["companies"])
        self.has_guides = bool(list((config.CONTENT_DIR / "guides").glob("*.md")))
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        shutil.copytree(config.STATIC_DIR, d / "static")

        raw = load(config.DATA_DIR / "launches.json", {"items": []})
        launches = [prepare_launch(x, self.now) for x in raw.get("items", [])]
        history = load(config.DATA_DIR / "launch_history.json", {})
        status = load(config.DATA_DIR / "status.json", {})
        jp = load(config.CONTENT_DIR / "japan_launches.json")
        viewing = load(config.CONTENT_DIR / "viewing.json")
        rhist = load(config.CONTENT_DIR / "rocket_history.json")
        proc = prepare_procurement(load(config.DATA_DIR / "procurement.json", {"items": {}})["items"], self.now)

        data_time = parse_iso((status.get("launches") or {}).get("last_success"))
        data_label = f"{jst_date(data_time)} {jst_time(data_time)}" if data_time else "不明"

        upcoming = [x for x in launches if x["upcoming"]]
        dated = sorted([x for x in upcoming if x["dated"]], key=lambda x: x["dt"])
        undated = sorted([x for x in upcoming if not x["dated"]], key=lambda x: x["dt"] or self.now)
        results = sorted([x for x in launches if not x["upcoming"] and x.get("dt")],
                         key=lambda x: x["dt"], reverse=True)[:30]

        jpages = [prepare_japan_page(p, launches, history, self.now) for p in jp["pages"]]
        for p in jpages:
            x = p.get("ll2")
            if not x:
                continue
            x["rocket_name"] = p["name"]
            x["mission_ja"] = ("、".join(y["name"] for y in p["payload"]) if p["payload"] else "搭載物は公表資料に記載なし")
            x["mission_type_ja"] = ""
            x["provider_ja"] = p["provider"]
            x["page"] = p["slug"]
            if p.get("ws") and not p["changed"] and x.get("upcoming"):
                x["dt"], x["when"] = p["ws"], p["when"]
                x["status_label"], x["status_class"] = "公式発表", "go"
        # 写真（Launch Library 2 に登録されている、そのロケットの写真）。軽い WebP にして載せる
        imgs = Images(d)
        for x in launches:
            x["img"] = imgs.get(x.get("image"))
            x["img_credit"] = x.get("image_credit") or ""
        for p in jpages:
            x = p.get("ll2") or {}
            p["img"], p["img_credit"] = x.get("img"), x.get("img_credit", "")
        print(f"写真：新しく取り込んだ {imgs.new} 枚")
        jnext = [p for p in jpages if not p["past"]]
        jnext.sort(key=lambda p: p["ws"])

        photos = load(config.CONTENT_DIR / "photos.json", {"sites": {}})["sites"]
        common = dict(data_label=data_label, checked=jp["checked"], photos=photos)

        # トップ
        week_end = self.now + timedelta(days=7)
        this_week = [x for x in dated if x["dt"] <= week_end]
        self.render("home.html", "", title=f"{config.SITE_NAME}｜宇宙産業ポータル（宇宙の入札・公募、宇宙企業データベース、ロケット打ち上げ予定）",
                    description=self.home_desc(jnext, dated),
                    h1="宇宙産業ポータル",
                    jnext=jnext, this_week=this_week[:12], week_count=len(this_week), proc=proc, viewing=viewing["sites"], kigyo=self._kigyo_home(), guides=(_gs := self._guides()), picks=[g for g in _gs if g["img"]["kind"] != "none"][:5],
                    today=[x for x in dated if x.get("is_today")], results=results[:4],
                    today_date=jst_date(self.now),
                    jsonld=[self.ld_website(), self.ld_org()], **common)

        # 世界の打ち上げ予定
        self.render("launches.html", "launches/",
                    title="ロケット打ち上げ予定（日本時間）｜今日・今週の打ち上げと中継",
                    description=self.launches_desc(dated),
                    h1="ロケット打ち上げ予定（日本時間）",
                    crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/")],
                    dated=dated, undated=undated, results=results, jnext=jnext,
                    today=[x for x in dated if x.get("is_today")], **common)

        # 日本の打ち上げ
        self.render("japan.html", "launches/japan/",
                    title=(f"日本のロケット打ち上げ予定{jnext[0]['ws'].astimezone(JST).year}｜種子島・串本・内之浦（H3・カイロス）と実績"
                           if jnext and jnext[0].get("ws") else "日本のロケット打ち上げ予定｜種子島・串本・内之浦（H3・カイロス）と実績"),
                    description=self.japan_desc(jnext),
                    h1="日本のロケット打ち上げ予定と実績",
                    crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/"), ("日本の打ち上げ", "launches/japan/")],
                    jpages=jnext, jundated=jp["undated"], rhist=rhist, viewing=viewing["sites"], **common)

        # 号機ごと
        for p in jpages:
            site = viewing["sites"].get(p["site"])
            rk = {"h3": "H3", "kairos": "カイロス"}.get(p.get("rocket_page"))
            h1 = f"{p['name']} 打ち上げ結果" if p.get("launched") else f"{p['name']} 打ち上げ予定"
            self.render("launch_detail.html", f"launches/{p['slug']}/",
                        title=(f"{p['name']}の打ち上げ結果と日時" if p.get("launched")
                               else f"{p['name']}の打ち上げはいつ｜日時（日本時間）・見学・中継"),
                        description=self.detail_desc(p),
                        h1=h1,
                        jsonld=[self.ld_article(h1, self.detail_desc(p), f"launches/{p['slug']}/")],
                        crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/"), ("日本の打ち上げ", "launches/japan/"),
                                (p["name"], f"launches/{p['slug']}/")],
                        p=p, site=site, rocket_hist=(rhist["rockets"].get(rk) if rk else None), rk=rk, **common)

        # 見学
        self.render("kengaku.html", "kengaku/",
                    title="ロケット打ち上げの見学ガイド（種子島・串本・内之浦）",
                    description="種子島・スペースポート紀伊（串本・那智勝浦）・内之浦で、ロケットの打ち上げを見られる場所。見学場、駐車場、抽選や入場券などの決まりを、町と打ち上げ事業者の公式発表から確かめてまとめています。",
                    h1="ロケット打ち上げの見学ガイド",
                    crumbs=[("ホーム", ""), ("打ち上げの見学", "kengaku/")],
                    sites=viewing["sites"], jnext=jnext, **common)
        for key in ("tanegashima", "kii"):
            s = viewing["sites"][key]
            nexts = [p for p in jnext if p["site"] == key]
            self.render("kengaku_site.html", f"kengaku/{key}/", title=s["title"],
                        description=self.kengaku_desc(s, nexts),
                        h1=s["h1"],
                        jsonld=[self.ld_article(s["h1"], self.kengaku_desc(s, nexts), f"kengaku/{key}/",
                                                modified=s.get("checked") or viewing.get("checked", ""))],
                        crumbs=[("ホーム", ""), ("打ち上げの見学", "kengaku/"), (s["name"], f"kengaku/{key}/")],
                        s=s, nexts=nexts, **common)

        # 入札・公募
        self.render("nyusatsu.html", "nyusatsu/",
                    title="JAXAの入札・公募情報と宇宙関連の入札一覧（参加者確認公募の締切つき）",
                    description=self.proc_desc(proc),
                    h1="宇宙関連の入札・公募",
                    crumbs=[("ホーム", ""), ("宇宙関連の入札・公募", "nyusatsu/")],
                    proc=proc, proc_time=self.proc_time(status), **common)

        # 運営者
        self.render("about.html", "about/", title=f"運営者と編集方針｜{config.SITE_NAME}",
                    description=f"{config.SITE_NAME}（{config.SITE_DOMAIN}）は株式会社TOE（福岡市）が運営しています。載せている情報の出どころ、確かめ方、更新のしかた、誤りを見つけたときの連絡先。",
                    h1="運営者と編集方針", crumbs=[("ホーム", ""), ("運営者と編集方針", "about/")], **common)

        # 宇宙企業データベース（各社の公式サイトで確かめた内容。content/companies.json）
        kc = load(config.CONTENT_DIR / "kigyo_categories.json")["categories"]
        kd = load(config.CONTENT_DIR / "companies.json", {"companies": [], "checked": ""})
        comps = sorted(kd["companies"], key=lambda c: (c.get("name_en") or c["name"]).lower())
        cat_name = {c["id"]: c["name"] for c in kc}
        for c in kc:
            c["members"] = [x for x in comps if c["id"] in x["categories"]]
        if comps:
            self.render("kigyo.html", "kigyo/",
                        title=f"宇宙企業データベース｜日本の宇宙関連企業{len(comps)}社（ロケット・衛星・部品・データ）",
                        description=(f"日本の宇宙産業に関わる{len(comps)}社を、打ち上げ・衛星・部品と素材・地上設備・衛星データ・探査の6分野に分けて紹介。"
                                     "各社が宇宙で何をしているかを、公式サイトで確かめて書いています。取引先探しに。"),
                        h1="宇宙企業データベース", crumbs=[("ホーム", ""), ("宇宙企業データベース", "kigyo/")],
                        comps=comps, cats=kc, cat_name=cat_name, kchecked=kd.get("checked", ""), **common)
            for c in kc:
                if not c["members"]:
                    continue
                names = "・".join(x["name"] for x in c["members"][:4])
                kdesc = f"宇宙の{c['name']}に関わる日本の企業{len(c['members'])}社（{names}など）。各社が宇宙で何をしているか、主な製品と公式サイトを、公式の発表で確かめて載せています。"
                self.render("kigyo_cat.html", f"kigyo/{c['id']}/",
                            title=f"宇宙の{c['name']}の企業一覧（{len(c['members'])}社）｜宇宙企業データベース",
                            description=kdesc,
                            h1=f"{c['name']}の宇宙企業",
                            jsonld=[self.ld_article(f"{c['name']}の宇宙企業", kdesc, f"kigyo/{c['id']}/",
                                                    modified=kd.get("checked", ""))], crumbs=[("ホーム", ""), ("宇宙企業データベース", "kigyo/"), (c["name"], f"kigyo/{c['id']}/")],
                            cat=c, cats=kc, cat_name=cat_name, kchecked=kd.get("checked", ""), **common)

        # 参入ガイド（content/guides/*.md・公式の資料で確かめて書いたもの）
        guides = self._guides()
        if guides:
            self.render("guide_index.html", "guide/",
                        title="宇宙産業への参入ガイド｜JAXAの入札・国の支援制度・宇宙部品の品質",
                        description="宇宙の仕事を取りたい会社のための手引き。JAXAの入札・公募への参加のしかた、宇宙の事業で使える国の支援制度、宇宙で使う部品に求められる品質と試験を、公式の資料で確かめてまとめています。",
                        h1="宇宙産業への参入ガイド", crumbs=[("ホーム", ""), ("参入ガイド", "guide/")],
                        guides=guides, **common)
            for g in guides:
                self.render("guide.html", f"guide/{g['slug']}/", title=g["title"], description=g["description"],
                            h1=g["h1"], crumbs=[("ホーム", ""), ("参入ガイド", "guide/"), (g["h1"], f"guide/{g['slug']}/")],
                            g=g, guides=guides,
                            jsonld=[{"@context": "https://schema.org", "@type": "Article", "headline": g["h1"],
                                     "description": g["description"], "dateModified": max(g["checked"], g.get("publish", "")),
                                     **({"datePublished": g["publish"]} if g.get("publish") else {}),
                                     "author": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL},
                                     "publisher": {"@type": "Organization", "name": config.SITE_NAME},
                                     **({"image": f"{config.SITE_BASE_URL}/static/img/guides/{g['img'].get('file') or g['slug'] + '.webp'}"} if g["img"]["kind"] != "none" else {}),
                                     "mainEntityOfPage": self.url(f"guide/{g['slug']}/")}],
                            **common)

        self.write_ics(dated, jnext)
        self.write_extras()
        if not config.SITE_BASE_URL.startswith("http://localhost"):
            self.lm_path.write_text(json.dumps(self.lm, ensure_ascii=False, indent=1, sort_keys=True) + "\n")

    def _guides(self) -> list[dict]:
        import markdown as md_lib
        out = []
        for f in sorted((config.CONTENT_DIR / "guides").glob("*.md")):
            text = f.read_text(encoding="utf-8")
            m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.S)
            if not m:
                continue
            meta = {}
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            # 一覧、トップ、関連記事、サイトマップも掲載日を迎えた記事だけで組む。
            if "publish" in meta:
                day = datetime.strptime(meta["publish"], "%Y-%m-%d").date()
                if day > self.now.astimezone(JST).date():
                    continue
            body = m.group(2)
            html = md_lib.markdown(body, extensions=["tables", "sane_lists", "toc"],
                                   extension_configs={"toc": {"slugify": lambda v, sep: "s-" + hashlib.sha1(v.encode()).hexdigest()[:8]}})
            heads = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', html)
            # 本文の外部リンクは別窓にしない・nofollow を付けない（出典は公式のため）
            meta.update(body_html=_label_tables(html) if meta.get("publish") else html, heads=heads, order=int(meta.get("order", 50)),
                        chars=len(re.sub(r"<[^>]+>|\s", "", html)))
            out.append(meta)
        imgs = load(config.CONTENT_DIR / "guide_images.json", {"guides": {}})["guides"]
        for g in out:
            g["img"] = imgs.get(g["slug"], {"kind": "none"})
        out.sort(key=lambda g: (g["order"], g["slug"]))
        return out

    def _kigyo_home(self) -> dict:
        kc = load(config.CONTENT_DIR / "kigyo_categories.json")["categories"]
        kd = load(config.CONTENT_DIR / "companies.json", {"companies": []})
        comps = sorted(kd["companies"], key=lambda c: (c.get("name_en") or c["name"]).lower())
        cats = [dict(c, n=len([x for x in comps if c["id"] in x["categories"]])) for c in kc]
        return {"total": len(comps), "cats": cats, "names": [x["name"] for x in comps]}

    # --- 説明文（検索結果に出る文。実データから作る） -----------------------
    def home_desc(self, jnext, dated) -> str:
        parts = []
        if jnext:
            p = jnext[0]
            parts.append(f"次の日本の打ち上げは{p['name']}（{p['when']}、{p['site_detail'].split('（')[0]}）。")
        parts.append(f"JAXAなどの宇宙関連の入札・公募、日本の宇宙企業データベース、宇宙産業への参入ガイド、世界のロケット打ち上げ予定{len(dated)}件（日本時間）をまとめた宇宙産業ポータル。")
        return "".join(parts)

    def launches_desc(self, dated) -> str:
        s = f"世界のロケット打ち上げ予定{len(dated)}件を日本時間で一覧にしています。"
        if dated:
            x = dated[0]
            s += f"次は{x['rocket_name'].split('（')[0]}（{x['when']}、{x['site_ja']}）。"
        return s + "日時の確かさ（確定・暫定・未定）も表示。3時間ごとに更新。"

    def japan_desc(self, jnext) -> str:
        s = "日本のロケット（H3・カイロス・イプシロンSなど）の打ち上げ予定を日本時間で。"
        for p in jnext[:2]:
            s += f"{p['name']}は{p['when']}。"
        return s + "H3ロケットのこれまでの全打ち上げの結果も載せています。"

    def detail_desc(self, p) -> str:
        s = f"{p['name']}は{p.get('when', '日時未定')}に{p['site_detail'].split('（')[0]}から打ち上げ予定（予備期間{p['reserve']}）。"
        if p.get("payload"):
            s += f"搭載物は{p['payload'][0]['name']}。"
        return s + "見学場所、中継、延期の記録を公式発表と照らしてまとめています。"

    def kengaku_desc(self, s, nexts) -> str:
        names = "・".join(x["name"] for x in s["spots"])
        t = f"{s['name']}のロケット打ち上げを見られる場所（{names}）。"
        for p in nexts[:1]:
            t += f"{p['name']}（{p['when']}）の見学の決まりも載せています。"
        return t[:150]

    def proc_desc(self, proc) -> str:
        return (f"JAXA・内閣府・経済産業省・防衛省などが出している宇宙関連の入札・公募{proc['total']}件。"
                f"JAXAの参加者確認公募（ほかに出来る会社がいれば名乗り出られる公募）は締切つきで載せています。毎日更新。")

    def proc_time(self, status) -> str:
        t = parse_iso((status.get("procurement") or {}).get("checked_at"))
        return f"{jst_date(t)} {jst_time(t)}" if t else "不明"

    # --- 構造化データ ---------------------------------------------------
    def ld_org(self) -> dict:
        return {"@context": "https://schema.org", "@type": "Organization", "name": config.COMPANY_NAME,
                "url": config.COMPANY_URL}

    def ld_article(self, headline: str, description: str, path: str, *, modified: str = "",
                   image: str = "") -> dict:
        """編集部が書いた個別ページの Article。検索の点検（seo-daily）が個別ページに求める型。
        一覧（/kigyo/ など）には付けない。dateModified は人が確かめた日だけを入れる
        （自動収集で毎回変わる値を入れると、更新日の判定が毎回揺れるため）。"""
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": headline,
              "description": description, "inLanguage": "ja",
              "author": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL},
              "publisher": {"@type": "Organization", "name": config.SITE_NAME},
              "mainEntityOfPage": self.url(path)}
        if modified:
            ld["dateModified"] = modified
        if image:
            ld["image"] = image
        return ld

    def ld_website(self) -> dict:
        return {"@context": "https://schema.org", "@type": "WebSite", "name": config.SITE_NAME,
                "url": self.url(""), "inLanguage": "ja",
                "publisher": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL}}

    def ld_launch_event(self, p: dict, sites: dict) -> dict:
        s = sites.get(p["site"], {})
        ev = {"@context": "https://schema.org", "@type": "Event",
              "name": f"{p['name']} 打ち上げ", "startDate": p["window_start"],
              "eventStatus": "https://schema.org/EventScheduled",
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
              "location": {"@type": "Place", "name": p["site_detail"].split("（")[0],
                           "address": {"@type": "PostalAddress", "addressRegion": s.get("town", ""), "addressCountry": "JP"}},
              "organizer": {"@type": "Organization", "name": p["provider"]},
              "description": self.detail_desc(p), "url": self.url(f"launches/{p['slug']}/")}
        if p.get("window_end"):
            ev["endDate"] = p["window_end"]
        return ev

    # --- カレンダー・サイトマップほか -------------------------------------
    @staticmethod
    def _ics_esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    def write_ics(self, dated: list[dict], jnext: list[dict]) -> None:
        stamp = self.now.strftime("%Y%m%dT%H%M%SZ")

        def cal(name: str, events: list[tuple[str, datetime, datetime | None, str, str, str]]) -> str:
            lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{config.SITE_NAME}//launches//JA",
                     "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{self._ics_esc(name)}",
                     "X-WR-TIMEZONE:Asia/Tokyo", "REFRESH-INTERVAL;VALUE=DURATION:PT6H"]
            for uid, st, en, summ, loc, desc in events:
                if not en or en <= st:
                    en = st + timedelta(minutes=30)
                lines += ["BEGIN:VEVENT", f"UID:{uid}@{config.SITE_DOMAIN}", f"DTSTAMP:{stamp}",
                          f"DTSTART:{st.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                          f"DTEND:{en.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                          f"SUMMARY:{self._ics_esc(summ)}", f"LOCATION:{self._ics_esc(loc)}",
                          f"DESCRIPTION:{self._ics_esc(desc)}", "END:VEVENT"]
            lines.append("END:VCALENDAR")
            return "\r\n".join(lines) + "\r\n"

        jev = [(p["slug"], p["ws"], p["we"], f"🚀 {p['name']} 打ち上げ", p["site_detail"],
                f"予備期間 {p['reserve']}。最新は {self.url('launches/' + p['slug'] + '/')}") for p in jnext if p.get("ws")]
        allev = [(x["id"], x["dt"], parse_iso(x.get("window_end")), f"{x['rocket_name']}（{x['mission_ja']}）",
                  x["site_ja"], f"状態：{x['status_label']}。最新は {self.url('launches/')}")
                 for x in dated if x.get("id") and not x.get("time_tbd")
                 and (x.get("net_precision") in (None, "Minute", "Second", "Hour"))]
        (config.DIST_DIR / "calendar").mkdir(exist_ok=True)
        (config.DIST_DIR / "calendar" / "japan.ics").write_text(cal("日本のロケット打ち上げ（UCHU）", jev), encoding="utf-8")
        (config.DIST_DIR / "calendar" / "world.ics").write_text(cal("世界のロケット打ち上げ（UCHU）", allev), encoding="utf-8")

    def write_extras(self) -> None:
        d = config.DIST_DIR
        sm = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for p in self.pages:
            sm.append(f"<url><loc>{html_lib.escape(p['loc'])}</loc><lastmod>{p['lastmod']}</lastmod></url>")
        sm.append("</urlset>")
        (d / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8")
        robots_lines = [
            "User-agent: *",
            "Allow: /",
            "",
            "# AI検索・回答参照ボットは許可",
            "User-agent: GPTBot",
            "Allow: /",
            "User-agent: OAI-SearchBot",
            "Allow: /",
            "User-agent: ChatGPT-User",
            "Allow: /",
            "User-agent: ClaudeBot",
            "Allow: /",
            "User-agent: PerplexityBot",
            "Allow: /",
            "User-agent: Google-Extended",
            "Allow: /",
            "",
            "# 過剰クロール・スクレイピング系ボットを制限",
            "User-agent: Bytespider",
            "Disallow: /",
            "User-agent: CCBot",
            "Disallow: /",
            "User-agent: AhrefsBot",
            "Disallow: /",
            "User-agent: SemrushBot",
            "Disallow: /",
            "User-agent: MJ12bot",
            "Disallow: /",
            "User-agent: DotBot",
            "Disallow: /",
            "User-agent: PetalBot",
            "Disallow: /",
            "",
            f"Sitemap: {self.url('sitemap.xml')}",
        ]
        (d / "robots.txt").write_text("\n".join(robots_lines) + "\n", encoding="utf-8")
        (d / ".nojekyll").write_text("", encoding="utf-8")
        html404 = self.env.get_template("404.html").render(
            site_name=config.SITE_NAME, base=config.SITE_BASE_URL, asset_v=self.asset_v,
            company=config.COMPANY_NAME, company_url=config.COMPANY_URL, ga_id="", crumbs=[], jsonld=[],
            title="ページが見つかりません", description="", h1="ページが見つかりません", canonical="", path="404")
        (d / "404.html").write_text(html404, encoding="utf-8")
        if config.SITE_DOMAIN:
            (d / "CNAME").write_text(config.SITE_DOMAIN + "\n", encoding="utf-8")
        key = (config.STATIC_DIR / "indexnow-key.txt").read_text().strip()
        (d / f"{key}.txt").write_text(key, encoding="utf-8")


def main() -> int:
    Site().build()
    from . import check
    return check.main()


if __name__ == "__main__":
    raise SystemExit(main())
