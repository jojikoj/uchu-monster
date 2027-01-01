"""UCHU（uchu.monster）のサイト生成。

作るページは、うちが中身を足したものだけ（旧 uchuchu.tech の反省。HANDOFF 2026-11-29）。
  /                     トップ（次の日本の打ち上げ・今週の世界の打ち上げ・受付中の公募）
  /industry/            宇宙産業マップ、国内・世界の分野別統計
  /launches/            ロケット打ち上げ予定（日本時間）。世界の予定を1枚に（ページ送りなし）
  /launches/japan/      日本のロケット打ち上げ予定と、これまでの打ち上げ実績
  /launches/<号機>/      日本の号機ごとのページ（公式発表と照合した日時・見学・中継・延期の記録）
  /kengaku/             ロケット打ち上げの見学ガイド（3射場）
  /kengaku/<射場>/       射場ごとの見学ガイド（見学場・駐車場・号機ごとの決まり）
  /nyusatsu/            宇宙関連の入札・公募（JAXA の参加者確認公募ほか）
  /nyusatsu/results/    JAXAの契約実績・金額分布と事例
  /nyusatsu/statistics/ 同期間の5年比較と集計CSV
  /kigyo/              企業検索・窓口・比較
  /products/           型番・事例の検索と比較、分野ごとの選定表
  /guide/              参入・技術・調達のガイド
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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import agenda, answers, awards, bids, budget, cabinet, config, contract_stats, deals, earth, feed, financing, fiscal, fleet, flight_board, industry, japan_results, labs, market, occupations, opportunities, projects, regions, research, routes, sales, sbir, selection, startups, statistics_index, tender_sources, terms, timeline, trade, vendors, visits, work_stats
from .images import Images
from .launch_data import FINAL, unique_launches
from .names import MISSION_TYPE_JA, PROVIDERS_JA, SITES_JA

JST = config.JST
WD = "月火水木金土日"

# Launch Library 2 の状態の定義（LL2 の説明による）
#   Go  = 公式・信頼できる情報で日時が決まっている
#   TBC = 公式発表を待っているが、日付はほぼ分かっている
#   TBD = 確かでない情報からの見込み（この日より前には打ち上げない、という意味の日付）
STATUS_JA = {"Go": ("予定時刻あり", "go"), "TBC": ("暫定", "tbc"), "TBD": ("未定", "tbd"),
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
    # 新しい精度区分は日付が確定するまで時刻に変換しない。
    return "日付未定"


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
    upcoming = bool(it.get("upcoming")) and status not in FINAL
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
    time_tbd = bool(dt and not fz and upcoming and dt.astimezone(timezone.utc).hour == 0 and dt.astimezone(timezone.utc).minute == 0 and dt.second == 0
                    and status in ("TBD", "TBC"))
    if dt is None:
        it["when"] = "日時未定"
    elif fz:
        it["when"] = fz
    elif time_tbd or it.get("net_precision") == "Day":
        it["when"] = jst_date(dt) + "　時刻未定"
    elif it.get("net_precision") == "Hour" and upcoming:
        it["when"] = f"{jst_date(dt)} {dt.astimezone(JST).hour}時台"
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
    it["time_tbd"] = time_tbd or it.get("net_precision") == "Day"
    it["region"] = COUNTRIES.get(it.get("country"), it.get("country") or "未公表")
    it["is_japan"] = "JPN" in (it.get("country"), it.get("provider_country"))
    return it


COUNTRIES = {"JPN": "日本", "USA": "米国", "GUF": "仏領ギアナ", "NZL": "ニュージーランド",
             "CHN": "中国", "IND": "インド", "RUS": "ロシア", "KAZ": "カザフスタン",
             "NOR": "ノルウェー", "AUS": "オーストラリア", "GBR": "英国", "BRA": "ブラジル",
             "KOR": "韓国", "PRK": "北朝鮮", "ISR": "イスラエル", "IRN": "イラン",
             "ITA": "イタリア", "DEU": "ドイツ", "FRA": "フランス", "ESP": "スペイン",
             "SWE": "スウェーデン", "CAN": "カナダ", "TWN": "台湾"}


# --- 日本の号機ページ -----------------------------------------------------
def match_ll2(page: dict, launches: list[dict]) -> dict | None:
    # 同一の号機でも、英語の搭載物名が途中で変更されることがある。
    lid = page.get("ll2_id")
    if lid:
        linked = next((it for it in launches if it.get("id") == lid), None)
        if linked is not None:
            return linked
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
        tbd = bool(dt and dt.astimezone(timezone.utc).hour == 0 and dt.astimezone(timezone.utc).minute == 0 and dt.second == 0 and c.get("precision") in (None, "Day")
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
        approx = "頃" if p.get("approximate") else ""
        p["when_time"] = jst_time(ws) + approx + (f"〜{jst_time(we)}{approx}" if we else "")
        local = ws.astimezone(JST)
        p["compact_date"] = f"{local.month}/{local.day}（{WD[local.weekday()]}）"
        p["when"] = f"{p['when_date']} {p['when_time']}"
        p["days_left"] = (ws.astimezone(JST).date() - now.astimezone(JST).date()).days
    ll2 = match_ll2(p, launches)
    p["ll2"] = ll2
    p["history"] = history_rows(history, ll2.get("id") if ll2 else None)
    # 6時間で機械的に「過去」にしない（延期のときに、いちばん見られる時期にページが一覧から消えるため）。
    # 結果が出たか、取り込みデータが無いまま予備期間を過ぎたときだけ過去にする。
    launched = bool(ll2 and not ll2.get("upcoming") and ll2.get("status") in FINAL)
    end_of_reserve = parse_iso(p.get("reserve_until"))
    p["past"] = launched or bool(end_of_reserve and now > end_of_reserve and not (ll2 and ll2.get("upcoming")))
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
                                 f"変わっています。お出かけの前に打ち上げ事業者の最新の発表をご確認ください。")
    if not launched and we and now > we and not p["past"]:
        p["changed"] = True
        p["state_label"], p["state_class"] = "発表時刻を経過・結果未確認", "tbc"
        p["changed_note"] = "発表された時間帯を過ぎました。実施・延期の情報は打ち上げ事業者の発表をご確認ください。"
    if p["past"] and not launched:
        p["state_label"], p["state_class"] = "予備期間を経過・結果未確認", "tbc"
    p["launched"] = launched
    if launched:
        p["result_label"], p["result_class"] = STATUS_JA[ll2["status"]]
        p["state_label"], p["state_class"] = f"打ち上げ済み（{p['result_label']}）", p["result_class"]
    visits.prepare(p, now, jst_date, jst_time)
    return p


# --- 入札・公募 -----------------------------------------------------------
CATEGORY_RULES = [
    ("衛星データの利用", ("衛星データ", "衛星画像", "SAR衛星", "衛星を用いた", "人工衛星からの取得データ", "衛星AIS", "光学衛星データ", "高解像度衛星")),
    ("工事・設備", ("工事", "修繕", "改修工事", "新築")),
    ("調査・設計", ("調査", "概念検討", "概念設計", "検討", "研究支援")),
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
    return "役務・運用"


def prepare_procurement(items: dict, now: datetime) -> dict:
    return bids.prepare(items, now, categorize)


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
        css = b"".join(p.read_bytes() for p in sorted(config.STATIC_DIR.iterdir()) if p.suffix in {".css", ".js"})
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
            jsonld=[json.dumps(x, ensure_ascii=False).replace("<", r"\u003c") for x in ld], ga_id=(config.GA_MEASUREMENT_ID if config.SITE_BASE_URL == "https://" + config.SITE_DOMAIN else ""),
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
        kigyo = industry.directory()
        kc, comps, cat_name = kigyo["cats"], kigyo["companies"], kigyo["names"]
        guides = self._guides()
        catalog = industry.catalog(comps)
        contracts = awards.load(comps)
        topics = industry.connect_guides(guides)
        catalog["selection"] = selection.prepare(catalog, guides, contracts)
        testing = labs.prepare(comps, guides)
        self.has_kigyo = bool(comps)
        self.has_guides = bool(guides)
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        shutil.copytree(config.STATIC_DIR, d / "static")

        raw = load(config.DATA_DIR / "launches.json", {"items": []})
        launches = [prepare_launch(x, self.now) for x in unique_launches(raw.get("items", []))]
        history = load(config.DATA_DIR / "launch_history.json", {})
        status = load(config.DATA_DIR / "status.json", {})
        jp = load(config.CONTENT_DIR / "japan_launches.json")
        viewing = load(config.CONTENT_DIR / "viewing.json")
        rhist = load(config.CONTENT_DIR / "rocket_history.json")
        notices = load(config.DATA_DIR / "procurement.json", {"items": {}})["items"]
        proc = prepare_procurement(bids.with_direct(notices), self.now)
        proc["feeds"] = tender_sources.summarize(status, notices, self.now)

        bids.write_calendars(proc, self.now, self._ics_esc)
        business = opportunities.prepare(self.now)
        opportunities.attach_companies(business, comps)
        opportunities.export(business, self.now, self._ics_esc)
        data_time = parse_iso((status.get("launches") or {}).get("last_success"))
        data_label = f"{jst_date(data_time)} {jst_time(data_time)}" if data_time else "不明"

        upcoming = [x for x in launches if x["upcoming"]]
        dated = sorted([x for x in upcoming if x["dated"]], key=lambda x: x["dt"])
        undated = sorted([x for x in upcoming if not x["dated"]], key=lambda x: x["dt"] or self.now)
        results = sorted([x for x in launches if not x["upcoming"] and x.get("dt") and x.get("status") in FINAL],
                         key=lambda x: x["dt"], reverse=True)[:30]

        jpages = [prepare_japan_page(p, launches, history, self.now) for p in jp["pages"]]
        linked_ids = [p["ll2"]["id"] for p in jpages if p["ll2"]]
        if len(linked_ids) != len(set(linked_ids)):
            raise ValueError("打ち上げデータに号機の重複があります")
        for p in jpages:
            x = p.get("ll2")
            if not x:
                continue
            x["rocket_name"] = p["name"]
            x["mission_ja"] = ("、".join(y["name"] for y in p["payload"]) if p["payload"] else "搭載物は公表資料に記載なし")
            x["mission_type_ja"] = ""
            x["provider_ja"] = p["provider"]
            x["page"] = p["slug"]
            x["change_warning"] = p["changed"] or p["past"]
            if p.get("ws") and not p["changed"] and x.get("upcoming"):
                x["dt"], x["when"] = p["ws"], p["when"]
                x["md"] = p["compact_date"].split("（")[0]
                x["window_start"], x["window_end"] = p.get("window_start"), p.get("window_end")
                x["official_time"] = p.get("when_time")
                x["is_today"] = p["days_left"] == 0
                x["time_tbd"], x["net_precision"], x["dated"] = False, "Minute", True
                x["status_label"], x["status_class"] = "公式発表", "go"
        # 公式発表を優先した後で並べ直す。発表前に日付未定だった機体も含める。
        dated = sorted((x for x in upcoming if x["dated"]), key=lambda x: x["dt"])
        undated = [x for x in undated if not x["dated"]]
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
        hub = market.prepare(kigyo, catalog, business["needs"], guides)
        firms = {c["id"]: c for c in comps}
        sectors = {s["id"]: s for s in hub["sectors"]}
        articles = {g["slug"]: g for g in guides}
        cases = research.cases(firms, sectors, articles)
        hub["cases"] = cases
        hub["earth"] = earth.prepare(cases, articles)
        research.render(self, hub["earth"])
        hub["history"] = trade.history(firms, contracts, articles)
        hub["history"]["work"] = work_stats.prepare(hub["history"])
        hub["cabinet"] = cabinet.prepare(firms, articles)
        research.render(self, hub["cabinet"], research.BUY)
        cabinet.write(hub["cabinet"])
        hub["routes"] = routes.prepare(firms, articles)
        research.render(self, hub["routes"], research.BUY)
        routes.write(hub["routes"])
        hub["vendors"] = vendors.prepare(hub["history"], firms)
        hub["history"]["vendors"] = hub["vendors"]
        vendors.write(hub["vendors"])
        research.render(self, hub["vendors"], research.BUY)
        hub["forecast"] = trade.forecast(hub["history"], articles, self.now.astimezone(JST).date())
        research.render(self, hub["forecast"], research.BUY)
        hub["japan_results"] = japan_results.prepare(rhist, photos)
        research.render(self, hub["japan_results"], ("日本の打ち上げ予定", "launches/japan/"))
        japan_results.write(hub["japan_results"])
        hub["agenda"] = agenda.prepare(proc, business, self.now, self._ics_esc)
        research.render(self, hub["agenda"], research.BUY)
        hub["fund"] = research.fund(firms, sectors, articles)
        hub["updates"] = research.updates(firms, sectors, articles)
        hub["sales"] = sales.prepare(firms, sectors, articles)
        hub["deals"] = deals.prepare(firms, sectors, catalog["rows"], articles)
        research.render(self, hub["deals"])
        deals.write(hub["deals"])
        hub["fleet"] = fleet.prepare(firms, articles)
        research.render(self, hub["fleet"])
        fleet.write(hub["fleet"])
        hub["sbir"] = sbir.prepare(firms, articles)
        research.render(self, hub["sbir"])
        sbir.write(hub["sbir"])
        hub["budget"] = budget.prepare(articles, sectors)
        hub["regions"] = regions.prepare(comps, testing, hub)
        research.render(self, hub["regions"])
        regions.write(hub["regions"])
        stats = contract_stats.load(contracts)
        contract_stats.write(stats)
        stats["fiscal"] = hub["history"]["fiscal"]
        fiscal.write(stats["fiscal"])
        stats["work"] = hub["history"]["work"]
        work_stats.write(stats["work"], stats["years"])
        hub["terms"] = terms.prepare(articles)
        research.render(self, hub["terms"])
        hub["startups"] = startups.prepare(hub, firms, sectors, articles)
        hub["startups"]["lunar"] = startups.lunar_example(hub)
        hub["financing"] = financing.prepare(firms, sectors, articles, hub["startups"], hub["sales"], hub["fund"], hub["history"])
        hub["jobs"] = occupations.prepare(firms, articles, self.now)
        research.render(self, hub["jobs"])
        occupations.write(hub["jobs"])
        research.render(self, hub["financing"])
        financing.write(hub["financing"])
        research.render(self, hub["startups"])
        startups.write(hub["startups"])
        research.render(self, hub["history"], research.BUY)
        statistics_index.aggregate(hub["fund"], hub["fund"]["source_calls"])
        hub["answers"] = answers.prepare(articles, testing, self.now)
        answers.check_awards(hub["answers"], hub)
        answers.attach_calendars(hub["answers"], hub["agenda"], business["matching"])
        for group in hub["answers"].values():
            research.render(self, group)
            answers.write(group)
        research.connect(firms)
        hub["projects"] = projects.prepare(hub, articles)
        research.render(self, hub["projects"])
        projects.write(hub["projects"])
        hub["timeline"] = timeline.prepare(hub, firms, articles)
        research.render(self, hub["timeline"])
        timeline.write(hub["timeline"])
        statistics_index.prepare(hub, stats, business["needs"])
        research.render(self, hub["budget"])
        budget.write(hub["budget"])
        research.render(self, hub["sales"])
        sales.write(hub["sales"])
        research.render(self, hub["updates"])
        research.render(self, hub["fund"])
        research.render(self, cases)
        market.write(hub["facts"])
        self.render("industry.html", market.PATH, h1=hub["title"], hub=hub,
                    title="宇宙産業マップ｜市場規模・9分野の仕事と企業・契約例｜UCHU",
                    description=market.DESCRIPTION, crumbs=[("ホーム",""), (market.TITLE,market.PATH)],
                    jsonld=market.schema(hub))
        common = dict(data_label=data_label, checked=jp["checked"], photos=photos, topics=topics, catalog=catalog, contracts=contracts, testing=testing, business=business)
        board = visits.chart(jnext, viewing["sites"])
        schedule = flight_board.prepare(dated, undated, results, history, self.now)
        industry.search_data(comps, guides, proc, jnext, viewing["sites"], dated + undated, catalog["rows"], contracts, catalog["selection"], testing, business, hub=hub, plans=jp["undated"])

        # トップ
        this_week = schedule["week"]
        self.render("home.html", "", title=f"{config.SITE_NAME}｜宇宙産業ポータル（企業・市場・入札・公募・ロケット打ち上げ予定）",
                    description=self.home_desc(jnext, dated),
                    h1="宇宙産業ポータル",
                    jnext=jnext, this_week=[x for x in this_week if not x.get("page")][:12], week_count=len(this_week), proc=proc, viewing=viewing["sites"], kigyo=kigyo, guides=guides, picks=[g for g in guides if g["img"]["kind"] == "photo"][:5],
                    schedule=schedule, results=results[:4], portal=hub,
                    jsonld=[self.ld_website(), self.ld_org()], **common)

        # 世界の打ち上げ予定
        launch_regions = sorted({x["region"] for x in dated + undated + results}, key=lambda s: (s != "日本", s))
        self.render("launches.html", "launches/", regions=launch_regions,
                    title="ロケット打ち上げ予定（日本時間）｜今日・今週の打ち上げと中継",
                    description=self.launches_desc(dated),
                    h1="ロケット打ち上げ予定（日本時間）",
                    crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/")],
                    dated=dated, undated=undated, results=results, jnext=jnext,
                    schedule=schedule, **common)

        # 日本の打ち上げ
        self.render("japan.html", "launches/japan/",
                    title=(f"日本のロケット打ち上げ予定{jnext[0]['ws'].astimezone(JST).year}｜種子島・串本・内之浦（H3・カイロス・イプシロン）と実績"
                           if jnext and jnext[0].get("ws") else "日本のロケット打ち上げ予定｜種子島・串本・内之浦（H3・カイロス・イプシロン）と実績"),
                    description=self.japan_desc(jnext),
                    h1="日本のロケット打ち上げ予定と実績",
                    crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/"), ("日本の打ち上げ", "launches/japan/")],
                    board=board, jpages=jnext, jundated=jp["undated"], rhist=rhist, viewing=viewing["sites"], **common)

        # 号機ごと
        for p in jpages:
            site = viewing["sites"].get(p["site"])
            rk = {"h3": "H3", "kairos": "カイロス", "epsilon": "イプシロン"}.get(p.get("rocket_page"))
            h1 = f"{p['name']} 打ち上げ結果" if p.get("launched") else f"{p['name']} 打ち上げ予定"
            self.render("launch_detail.html", f"launches/{p['slug']}/",
                        title=(f"{p['name']}の打ち上げ結果と日時" if p.get("launched")
                               else f"{p['name']}の打ち上げ予定｜{p['when_date'].split('（')[0] if not p['changed'] else '変更情報'}・見学・中継"),
                        description=self.detail_desc(p),
                        h1=h1,
                        jsonld=[self.ld_article(h1, self.detail_desc(p), f"launches/{p['slug']}/",
                                                modified=p.get("checked"), image=self.url(photos[p["site"]]["src"].lstrip("/")))],
                        crumbs=[("ホーム", ""), ("ロケット打ち上げ予定", "launches/"), ("日本の打ち上げ", "launches/japan/"),
                                (p["name"], f"launches/{p['slug']}/")],
                        p=p, site=site, rocket_hist=(rhist["rockets"].get(rk) if rk else None), rk=rk, **common)

        # 見学
        self.render("kengaku.html", "kengaku/",
                    title="ロケット打ち上げの見学ガイド（種子島・串本・内之浦）",
                    description="種子島・スペースポート紀伊（串本・那智勝浦）・内之浦で、ロケットの打ち上げを見られる場所。見学場、駐車場、抽選や入場券などの決まりを、町と打ち上げ事業者の公式発表から確かめてまとめています。",
                    h1="ロケット打ち上げの見学ガイド",
                    crumbs=[("ホーム", ""), ("打ち上げの見学", "kengaku/")],
                    sites=viewing["sites"], board=board, jnext=jnext, **common)
        for key in ("tanegashima", "kii", "uchinoura"):
            s = viewing["sites"][key]
            nexts = [p for p in jnext if p["site"] == key]
            visits.check_fares(s)
            title, h1 = visits.heading(s, nexts)
            self.render("kengaku_site.html", f"kengaku/{key}/", title=title,
                        description=self.kengaku_desc(s, nexts),
                        h1=h1,
                        jsonld=[self.ld_article(h1, self.kengaku_desc(s, nexts), f"kengaku/{key}/",
                                                modified=s.get("checked") or viewing.get("checked", ""),
                                                image=self.url(photos[key]["src"].lstrip("/")))],
                        crumbs=[("ホーム", ""), ("打ち上げの見学", "kengaku/"), (s["name"], f"kengaku/{key}/")],
                        s=s, nexts=nexts, **common)

        # 入札・公募
        self.render("nyusatsu.html", "nyusatsu/",
                    title="JAXAの入札・公募情報と宇宙関連の入札一覧（参加者確認公募の締切つき）",
                    description=self.proc_desc(proc),
                    h1="宇宙関連の入札・公募",
                    crumbs=[("ホーム", ""), ("宇宙関連の入札・公募", "nyusatsu/")],
                    proc=proc,
                    jsonld=industry.collection("宇宙関連の入札・公募", "nyusatsu/",
                        ((r["name"], "nyusatsu/#bid-" + r["id"]) for r in proc["rows"])), **common)

        for op in business.values():
            self.render(op["key"] + ".html", op["path"], title=op["title"] + "｜" + config.SITE_NAME,
                        description=op["description"], h1=op["h1"], jsonld=opportunities.schema(op),
                        crumbs=[("ホーム", ""), ("入札・公募", "nyusatsu/"),
                                ("公開ニーズ" if op["key"] == "needs" else "商談会と技術提案", op["path"])],
                        op=op, **common)

        self.render("contract_stats.html", contract_stats.PATH,
                    title=f"JAXAの契約金額を5年比較｜物品・役務の月別中央値とCSV（2022〜2026年）｜{config.SITE_NAME}",
                    description=stats["description"], h1="JAXAの契約金額は4月とその後でどう違う？",
                    crumbs=[("ホーム", ""), ("入札・公募", "nyusatsu/"), ("契約実績と金額", "nyusatsu/results/"),
                            ("5年の比較", contract_stats.PATH)],
                    jsonld=[contract_stats.schema(stats), *statistics_index.contract_schemas(stats)], stats=stats, **common)

        self.render("results.html", "nyusatsu/results/",
                    title=f"JAXAの契約実績・金額を調べる｜2026年4〜10月の物品・役務、{contracts['total']}例｜{config.SITE_NAME}",
                    description=(f"JAXAが公表した競争入札の物品・役務{contracts['rows']:,}行を調べ、変更契約・単価契約と0円の行を除く"
                                 f"{contracts['summary']['all']['count']}行を集計。部品加工や試験など{contracts['total']}の事例を業務、契約先、金額で絞れます。"),
                    h1="JAXAの契約実績と金額",
                    crumbs=[("ホーム", ""), ("入札・公募", "nyusatsu/"), ("契約実績と金額", "nyusatsu/results/")],
                    jsonld=industry.collection("JAXA契約事例", "nyusatsu/results/",
                        ((r["work"], "nyusatsu/results/#record-" + str(r["id"])) for r in contracts["examples"])),
                    **common)

        # 運営者
        self.render("about.html", "about/", title=f"運営者と編集方針｜{config.SITE_NAME}",
                    description=f"{config.SITE_NAME}（{config.SITE_DOMAIN}）は株式会社TOE（福岡市）が運営しています。載せている情報の出どころ、確かめ方、更新のしかた、誤りを見つけたときの連絡先。",
                    h1="運営者と編集方針", crumbs=[("ホーム", ""), ("運営者と編集方針", "about/")], **common)

        # 宇宙企業データベース
        def directory_schema(label, path, entries):
            return industry.collection(label, path, ((c["name"], path + "#" + c["id"]) for c in entries))

        if comps:
            self.render("products.html", "products/",
                        title=f"宇宙部品・加工事例の比較｜衛星の推進機、構体、電源など{catalog['total']}件｜{config.SITE_NAME}",
                        description=(f"国内のメーカーや取扱会社{catalog['makers']}社の宇宙関連製品と加工・採用事例を型番、用途、仕様で検索。"
                                     "推進機の推力と電力、電源の出力などを最大4件ずつ比較。出典と見積り前の確認事項も掲載。"),
                        h1="宇宙部品・加工事例", crumbs=[("ホーム", ""), ("宇宙部品・加工事例", "products/")],
                        jsonld=industry.collection("宇宙部品・加工事例", "products/",
                                                   ((p["name"], "products/#p-" + p["id"]) for p in catalog["rows"])),
                        **common)
            for f in catalog["selection"].values():
                self.render("selection.html", f["path"], title=f["title"] + "｜" + config.SITE_NAME,
                            h1=f["h1"], description=f["lead"], field=f,
                            crumbs=[("ホーム", ""), ("宇宙部品・加工事例", "products/"), (f["label"], f["path"])],
                            jsonld=selection.schema(f), **common)
            for lab in testing.values():
                self.render("labs.html", lab["path"], title=lab["title"] + "｜" + config.SITE_NAME,
                            h1=lab["h1"], description=lab["description"], lab=lab,
                            crumbs=[("ホーム", ""), ("宇宙企業データベース", "kigyo/"), ("試験・評価", "kigyo/test/"),
                                    (lab["subject"], lab["path"])], jsonld=labs.schema(lab), **common)
            self.render("kigyo.html", "kigyo/",
                        title=f"宇宙企業データベース｜日本の宇宙関連企業{len(comps)}社（ロケット・衛星・部品・データ）",
                        description=(f"日本の宇宙産業に関わる{len(comps)}社を、打ち上げ・衛星・部品と素材・試験と評価・地上設備・衛星データ・探査の7分野に分けて紹介。"
                                     "製品・技術・都道府県で絞り、実績、技術提案窓口や公式情報を比較できます。"),
                        h1="宇宙企業データベース", crumbs=[("ホーム", ""), ("宇宙企業データベース", "kigyo/")],
                        comps=comps, cats=kc, cat_name=cat_name, kigyo=kigyo,
                        jsonld=directory_schema("宇宙企業データベース", "kigyo/", comps), **common)
            for c in kc:
                if not c["members"]:
                    continue
                names = "・".join(x["name"] for x in c["members"][:4])
                kdesc = f"宇宙の{c['name']}に関わる日本の企業{len(c['members'])}社（{names}など）。各社が宇宙で何をしているか、主な製品と公式サイトを、公式の発表で確かめて載せています。"
                heading = f"{c['name']}の宇宙企業"
                headline = f"宇宙の{c['name']}の企業一覧（{len(c['members'])}社）｜宇宙企業データベース"
                if c["id"] == "test":
                    heading = "宇宙の試験設備と評価会社"
                    headline = f"熱真空・振動試験の設備と料金、試験・評価の企業{len(c['members'])}社｜" + config.SITE_NAME
                    kdesc = ("衛星や宇宙部品の試験先を選ぶ。国内で利用を相談できる"
                             f"熱真空試験{testing['thermal-vacuum']['count']}件と振動試験{testing['vibration']['count']}件の設備・サービスに加え、"
                             f"試験と評価に関わる企業{len(c['members'])}社の実績と窓口を掲載。")
                self.render("kigyo_cat.html", f"kigyo/{c['id']}/",
                            title=headline, description=kdesc, h1=heading,
                            jsonld=directory_schema(c["name"], f"kigyo/{c['id']}/", c["members"]),
                            crumbs=[("ホーム", ""), ("宇宙企業データベース", "kigyo/"), (c["name"], f"kigyo/{c['id']}/")],
                            cat=c, comps=c["members"], cats=kc, cat_name=cat_name, kigyo=kigyo,
                            related=next((g for g in guides if g["slug"] == c["brief"]["guide"]), None), **common)

        # 参入ガイド（content/guides/*.md・公式の資料で確かめて書いたもの）
        if guides:
            self.render("guide_index.html", "guide/",
                        title="宇宙産業への参入ガイド｜商談・JAXA入札・見積り・衛星部品の試験",
                        description="町工場の宇宙参入、メーカーへの技術提案、JAXAの入札・公募、試作費と資金繰り、熱真空試験・振動試験の依頼先、衛星画像の探し方が分かる実務ガイド。料金の計算例と公式資料を掲載しています。",
                        h1="宇宙産業への参入ガイド", crumbs=[("ホーム", ""), ("参入ガイド", "guide/")],
                        guides=guides, jsonld=industry.collection("宇宙産業への参入ガイド", "guide/",
                            ((g["h1"], f"guide/{g['slug']}/") for g in guides)), **common)
            for g in guides:
                self.render("guide.html", f"guide/{g['slug']}/", title=g["title"], description=g["description"],
                            h1=g["h1"], crumbs=[("ホーム", ""), ("参入ガイド", "guide/"), (g["h1"], f"guide/{g['slug']}/")],
                            g=g, guides=g["related"],
                            jsonld=[{"@context": "https://schema.org", "@type": "Article", "headline": g["h1"],
                                     "articleSection": g["kind"], "inLanguage": "ja",
                                     "description": g["description"], "dateModified": g["updated"],
                                     **({"citation": g["citations"]} if g["citations"] else {}),
                                     **({"datePublished": g["publish"]} if g.get("publish") else {}),
                                     "author": {"@type": "Organization", "name": "UCHU編集部", "url": self.url("about/")},
                                     "publisher": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL},
                                     **({"image": f"{config.SITE_BASE_URL}/static/img/guides/{g['img'].get('file') or g['slug'] + '.webp'}"} if g["img"]["kind"] != "none" else {}),
                                     "mainEntityOfPage": self.url(f"guide/{g['slug']}/")}],
                            **common)

        self.write_ics(dated, jnext)
        feed.write(guides, hub["updates"]["rows"], self.now)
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
            citations = [html_lib.unescape(u) for u in re.findall(r'<a href="(https?://[^"]+)"', html)
                         if not u.startswith(config.SITE_BASE_URL + "/")]
            parts = []
            for n, chunk in enumerate(html.split("<!--uchu:")):
                tool, end, html_part = chunk.partition("-->") if n else ("", "", chunk)
                if n and (not end or not re.fullmatch("[a-z-]+", tool)):
                    raise ValueError("本文のツール指定を確認してください " + str(f))
                parts.append((tool, _label_tables(html_part)))
            meta.update(parts=parts, heads=heads, order=int(meta.get("order", 50)), citations=list(dict.fromkeys(citations)),
                        updated=max(meta["checked"], meta.get("modified", ""), meta.get("publish", "")),
                        chars=len(re.sub(r"<[^>]+>|\s", "", html)))
            out.append(meta)
        imgs = load(config.CONTENT_DIR / "guide_images.json", {"guides": {}})["guides"]
        for g in out:
            g["img"] = imgs.get(g["slug"], {"kind": "none"})
        out.sort(key=lambda g: (g["order"], int(g.get("priority", 50)), g["slug"]))
        return out

    # --- 説明文（検索結果に出る文。実データから作る） -----------------------
    def home_desc(self, jnext, dated) -> str:
        parts = ["宇宙産業の市場規模と9分野の仕事を調べ、企業・製品・試験先を比較。企業発表、宇宙戦略基金の採択課題、JAXAの入札・契約金額から日本と世界の打ち上げ予定まで、公式資料とともに紹介します。"]
        if jnext:
            p = jnext[0]
            parts.append(f"次の日本の打ち上げは{p['name']}（{p['when']}、{p['site_detail'].split('（')[0]}）。")
        return "".join(parts)

    def launches_desc(self, dated) -> str:
        s = f"世界のロケット打ち上げ予定{len(dated)}件を日本時間で一覧にしています。"
        x = next((x for x in dated if x.get("target") and x["dt"] > self.now), None)
        if x:
            s += f"直近の予定は{x['short_name']}（{x['when']}、{x['site_ja']}）。"
        return s + "今日の配信先、予定時刻と打ち上げ可能時間帯、日時の変更履歴と結果を確認できます。"

    def japan_desc(self, jnext) -> str:
        s = "日本のロケット（H3・カイロス・イプシロンSなど）の打ち上げ予定を日本時間で。"
        for p in jnext[:4]:
            s += p["name_short"] + ("は変更情報を確認中。" if p["changed"] else f"は{p['compact_date']}{p['when_time']}。")
        return s + "H3ロケットのこれまでの全打ち上げの結果も載せています。"

    def detail_desc(self, p) -> str:
        if p["launched"]:
            return f"{p['name']}の打ち上げ結果は{p['result_label']}。{p['site_detail']}からの打ち上げ時刻や日程の変更を、公式発表と記録から確認できます。"
        if p["changed"]:
            return f"{p['name']}の実施状況と予定の変更を確認中です。発表済みの時間帯、延期情報の確認先、射場と見学場の公式案内をまとめています。"
        s = f"{p['name']}は{p.get('when', '日時未定')}に{p['site_detail'].split('（')[0]}から打ち上げ予定（予備期間{p['reserve']}）。"
        if p.get("payload"):
            s += f"搭載物は{p['payload'][0]['name']}。"
        return s + "見学場所、中継、延期の記録を公式発表と照らしてまとめています。"

    def kengaku_desc(self, s, nexts) -> str:
        if s["slug"] == "tanegashima":
            dates = "、".join(p["name_short"] + "は" + p["when"] for p in nexts if not p["changed"])
            return (dates + "。" if dates else "") + "南種子町の見学場4か所の駐車台数、コスモテック展望公園の抽選と当選発表、予約なしで入れる場所、バスツアーの運行を解説します。"
        if s.get("description"):
            lead = next((p["name"] + "の予定は" + p["when"] + "。" for p in nexts if p.get("flight_file")), "")
            return lead + s["description"]
        names = "・".join(x["name"] for x in s["spots"])
        t = f"{s['name']}のロケット打ち上げを見られる場所（{names}）。"
        for p in nexts[:1]:
            t += f"{p['name']}（{p['when']}）の見学の決まりも載せています。"
        return t[:150]

    def proc_desc(self, proc) -> str:
        return (f"JAXAや官公庁・大学の宇宙関連の入札・公募を日本時間で掲載。期限前は{len(proc['open'])}件、"
                f"締切の確認が必要なものは{len(proc['check'])}件。発注機関・分野で絞り、参加者確認公募の資格、"
                "説明書の交付、参加連絡、提出の順に原文を確認できます。")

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
        stamp = self.now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        def cal(name: str, events: list[tuple[str, date, date | None, str, str, str]]) -> str:
            lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{config.SITE_NAME}//launches//JA",
                     "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{self._ics_esc(name)}",
                     "X-WR-TIMEZONE:Asia/Tokyo", "REFRESH-INTERVAL;VALUE=DURATION:PT6H"]
            for uid, st, en, summ, loc, desc in events:
                if isinstance(st, datetime):
                    times = [f"DTSTART:{st.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"]
                    if en and en > st:
                        times.append(f"DTEND:{en.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}")
                else:
                    if not en or en <= st:
                        en = st + timedelta(days=1)
                    times = [f"DTSTART;VALUE=DATE:{st:%Y%m%d}", f"DTEND;VALUE=DATE:{en:%Y%m%d}"]
                lines += ["BEGIN:VEVENT", f"UID:{uid}@{config.SITE_DOMAIN}", f"DTSTAMP:{stamp}", *times,
                          f"SUMMARY:{self._ics_esc(summ)}", f"LOCATION:{self._ics_esc(loc)}",
                          f"DESCRIPTION:{self._ics_esc(desc)}", "END:VEVENT"]
            lines.append("END:VCALENDAR")
            return "\r\n".join(map(bids.fold_line, lines)) + "\r\n"

        jev = [(p["slug"], p["ws"], p["we"], f"🚀 {p['name']} 打ち上げ予定時間帯", p["site_detail"],
                f"予備期間 {p['reserve']}。最新は {self.url('launches/' + p['slug'] + '/')}") for p in jnext if p.get("ws") and not p["changed"]]
        (config.DIST_DIR / "calendar").mkdir(exist_ok=True)
        allev = []
        for x in dated:
            if not x.get("single_ics"):
                continue
            link = self.url("launches/" + (x["page"] + "/" if x.get("page") else "#launch-" + x["id"]))
            details = x.get("window_text") or x.get("official_time")
            note = f"予定時間帯（日本時間）{details}。" if details else ""
            event = (x["id"], x["dt"], parse_iso(x.get("until")), f"{x['rocket_name']}（{x['mission_ja']}）",
                     x["site_ja"], f"{note}状態：{x['status_label']}。最新は {link}")
            allev.append(event)
            if not x.get("page"):
                (config.DIST_DIR / x["single_ics"]).write_text(cal(x["short_name"], [event]), encoding="utf-8")
        # 個別に保存する予定は購読用のカレンダーに混ぜない。
        for p in jnext:
            if p.get("flight_file"):
                flight = next(evt for evt in jev if evt[0] == p["slug"])
                (config.DIST_DIR / p["flight_file"]).write_text(cal(p["name"], [flight]), encoding="utf-8")
            for due in p.get("visit_entries", []):
                if due["passed"] or p["changed"]:
                    continue
                start = due["dt"].date() if due["day_only"] else due["dt"]
                finish = start + (timedelta(days=1) if due["day_only"] else timedelta(minutes=1))
                text = ("締切時刻の記載なし。定員で早期終了する場合があります。" if due["day_only"] else "")
                event = (Path(due["file"]).stem, start, finish, p["name"] + " " + due["label"] + " 締切", "",
                         text + "保存後の変更は反映されません。公式情報を確認してください。" + due["url"])
                (config.DIST_DIR / due["file"]).write_text(cal("打ち上げ見学の申込期限", [event]), encoding="utf-8")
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
            "# 検索・ページ参照と学習用途のクローラーを個別に設定",
            "User-agent: Claude-SearchBot",
            "Allow: /",
            "User-agent: Claude-User",
            "Allow: /",
            "User-agent: Perplexity-User",
            "Allow: /",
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
