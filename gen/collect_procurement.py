"""宇宙関連の入札・公募の収集。

集める先（どれも無料・公開）:
  1. JAXA 契約・調達情報（stage.tksc.jaxa.jp/compe/）
     - 技術提案方式・企画競争・参加者確認公募の公告（koukai/koukoku.html）
       参加者確認公募は「この会社と契約する予定だが、ほかにできる会社があれば名乗り出てほしい」という公募。
       製造業が JAXA の仕事に入る現実的な入口なので、この一覧の主役にする。
     - コンピュータ製品及びサービス調達の公示（koukai/comp.html）
     - 情報提供要請（RFI）（koukai/jouhou.html）
     一般競争入札の公告は JAXA の「入札情報公開システム」にあり、ここでは集めない（画面遷移式のため）。
  2. 官公需情報ポータル（中小企業庁 API）: 内閣府・防衛装備庁・自治体などの宇宙関連の公告。

data/procurement.json に積み上げる（一度載せた案件は消さない。状態は締切で判定する）。
取得に失敗した先は前回のデータを残し、status.json に失敗を書く。
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from . import config

ERA = {"令和": 2018, "平成": 1988}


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


def wareki_to_iso(s: str) -> str | None:
    """「令和8年11月11日」→「2026-11-11」。"""
    s = s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    m = re.search(r"(令和|平成)\s*(元|\d+)\s*年\s*(\d+)\s*月\s*(\d+)\s*日", s)
    if m:
        y = 1 if m.group(2) == "元" else int(m.group(2))
        return f"{ERA[m.group(1)] + y:04d}-{int(m.group(3)):02d}-{int(m.group(4)):02d}"
    m = re.search(r"(20\d\d)\s*年\s*(\d+)\s*月\s*(\d+)\s*日", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return None


def _clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", s).strip()


# --- 1. JAXA ------------------------------------------------------------
JAXA_PAGES = [
    # (ページ, 種別の既定, 見る見出し)
    ("koukai/koukoku.html", None, "技術提案方式・企画競争・参加者確認公募の公告（労働者派遣を除く）"),
    ("koukai/comp.html", "コンピュータ製品・サービス", None),
    ("koukai/jouhou.html", "情報提供要請（RFI）", None),
]


def _jaxa_get(path: str) -> str:
    r = requests.get(urllib.parse.urljoin(config.JAXA_COMPE, path), timeout=config.HTTP_TIMEOUT,
                     headers={"User-Agent": config.USER_AGENT})
    r.raise_for_status()
    return r.content.decode("cp932", "replace")


def parse_jaxa_koukoku(html: str, page: str) -> list[dict]:
    """公告の表（公告掲載日／契約管理番号／調達方式／資格区分／件名）を読む。選定結果の表は読まない。"""
    out = []
    start = html.find("技術提案方式・企画競争・参加者確認公募の公告（労働者派遣を除く）")
    end = html.find("企画競争（労働者派遣）の公告", start + 10)
    seg = html[start:end] if start >= 0 else ""
    for row in re.findall(r"<tr>(.*?)</tr>", seg, re.S):
        cells = re.findall(r"<t[hd][^>]*>(.*?)(?=<t[hd]|$)", row, re.S)
        if len(cells) < 5:
            continue
        issued = wareki_to_iso(_clean(cells[0]))
        if not issued:
            continue
        a = re.search(r'href="([^"]+)"[^>]*>(.*?)</a>', cells[4], re.S)
        if not a:
            continue
        url = urllib.parse.urljoin(urllib.parse.urljoin(config.JAXA_COMPE, page), a.group(1))
        out.append({
            "source": "jaxa",
            "org": "宇宙航空研究開発機構（JAXA）",
            "issued": issued,
            "contract_no": _clean(cells[1]),
            "method": _clean(cells[2]),
            "qualification": _clean(cells[3]),
            "name": _clean(a.group(2)),
            "url": url,
        })
    return out


def parse_jaxa_list(html: str, page: str, method: str) -> list[dict]:
    """日付と件名（PDFリンク）が並ぶだけの一覧（コンピュータ調達・RFI）を読む。"""
    out = []
    # 選定結果の節より前だけを見る
    cut = html.find("選定結果の公告", html.find("<h2") + 1)
    seg = html[:cut] if cut > 0 else html
    for row in re.findall(r"<tr>(.*?)(?=<tr>|</table>)", seg, re.S | re.I):
        d = wareki_to_iso(_clean(row))
        links = [(h, _clean(t)) for h, t in re.findall(r'href="([^"]+\.pdf)"[^>]*>(.*?)</a>', row, re.S | re.I)]
        links = [(h, t) for h, t in links if t and not t.startswith(("様式", "秘密保持"))]
        if not d or not links:
            continue
        a_href, name = links[0]
        out.append({
            "source": "jaxa",
            "org": "宇宙航空研究開発機構（JAXA）",
            "issued": d,
            "contract_no": "",
            "method": method,
            "qualification": "",
            "name": name,
            "url": urllib.parse.urljoin(urllib.parse.urljoin(config.JAXA_COMPE, page), a_href),
        })
    return out


def fetch_jaxa() -> tuple[list[dict], list[str]]:
    items, errors = [], []
    for page, method, _ in JAXA_PAGES:
        try:
            html = _jaxa_get(page)
            got = parse_jaxa_koukoku(html, page) if method is None else parse_jaxa_list(html, page, method)
            if not got:
                errors.append(f"jaxa {page}: 0件（ページの作りが変わったおそれ）")
            items += got
        except Exception as e:  # noqa: BLE001
            errors.append(f"jaxa {page}: {type(e).__name__}: {e}")
        time.sleep(1)
    return items, errors


# --- 2. 官公需情報ポータル ----------------------------------------------
KKJ_QUERIES = ["人工衛星", "ロケット", "宇宙機", "宇宙開発", "宇宙産業", "衛星データ", "宇宙"]
# 案件名にこの語が無いものは捨てる（概要の定型文で誤って当たるため）
KKJ_NAME_WORDS = ("宇宙", "衛星", "ロケット", "打上", "打ち上げ", "探査機", "宇宙機", "軌道上", "射場")
# 宇宙と関係ないのに語が当たるもの（実測 2026-11-29）
KKJ_EXCLUDE = ("消火ホース", "スーパーロケット", "ロケットストーブ", "ロケットモータの廃棄",
               "傷害保険", "バス借上げ", "海亀", "衛星放送", "衛星電話", "衛星携帯", "BS・CS",
               "ロケットランチャー")
KKJ_SKIP_ORGS = ("宇宙航空研究開発機構",)  # JAXA は自前のページから取る


def fetch_kkj(since: str) -> tuple[list[dict], list[str]]:
    seen, errors = {}, []
    for q in KKJ_QUERIES:
        url = config.KKJ_API + "?" + urllib.parse.urlencode(
            {"Query": q, "Count": 500, "CFT_Issue_Date": f"{since}/"})
        try:
            r = requests.get(url, timeout=60, verify=str(config.KKJ_CA_BUNDLE),
                             headers={"User-Agent": config.USER_AGENT})
            r.raise_for_status()
            root = ET.fromstring(r.content)
        except Exception as e:  # noqa: BLE001
            errors.append(f"kkj[{q}]: {type(e).__name__}: {e}")
            continue
        for sr in root.findall(".//SearchResult"):
            name = (sr.findtext("ProjectName") or "").strip()
            org = (sr.findtext("OrganizationName") or "").strip()
            key = (sr.findtext("Key") or "").strip()
            if not key or not name or any(o in org for o in KKJ_SKIP_ORGS):
                continue
            if not any(w in name for w in KKJ_NAME_WORDS) or any(x in name for x in KKJ_EXCLUDE):
                continue
            doc = (sr.findtext("ExternalDocumentURI") or "").strip()
            seen[key] = {
                "source": "kkj",
                "org": org,
                "issued": (sr.findtext("CftIssueDate") or "")[:10],
                "contract_no": "",
                "method": "",
                "qualification": "",
                "name": name,
                "url": doc if doc.startswith(("http://", "https://")) else "",
                "prefecture": (sr.findtext("PrefectureName") or "").strip(),
                "kkj_key": key,
                "summary": re.sub(r"\s+", " ", (sr.findtext("ProjectDescription") or ""))[:400],
            }
        time.sleep(1)
    return list(seen.values()), errors


def item_id(it: dict) -> str:
    base = it.get("contract_no") or it.get("kkj_key") or it.get("url") or it["name"]
    return hashlib.sha1(f'{it["source"]}|{base}|{it["name"]}'.encode()).hexdigest()[:12]


def main() -> int:
    status = _load("status.json", {})
    store = _load("procurement.json", {"items": {}})
    items: dict = store.get("items", {})
    now = _now()
    errors = []

    got_jaxa, e1 = fetch_jaxa()
    got_kkj, e2 = fetch_kkj(since="2026-04-01")
    errors += e1 + e2
    added = 0
    for it in got_jaxa + got_kkj:
        iid = item_id(it)
        if iid not in items:
            it["first_seen"] = now
            added += 1
            items[iid] = it
        else:
            first = items[iid].get("first_seen")
            keep = {k: v for k, v in items[iid].items() if k in ("deadline", "deadline_time", "deadline_checked", "category")}
            items[iid] = {**it, **keep, "first_seen": first}
        items[iid]["id"] = iid
        items[iid]["last_seen"] = now

    _save("procurement.json", {"generated_at": now, "items": items})
    status["procurement"] = {"checked_at": now, "ok": not errors, "errors": errors,
                             "jaxa": len(got_jaxa), "kkj": len(got_kkj), "added": added}
    _save("status.json", status)
    print(f"procurement: jaxa={len(got_jaxa)} kkj={len(got_kkj)} added={added} errors={len(errors)}")
    for e in errors:
        print("  ", e, file=sys.stderr)
    return 0 if (got_jaxa or got_kkj) else 1



# --- 締切の読み取り（JAXA の公告PDF）-------------------------------------
# 推測で日付を出さない。「期限： 2026 年 11 月 26 日（木） 15 時」のように、
# 「期限：」の直後に日付が来る書き方のときだけ読む（参加者確認公募の様式）。
# それ以外は締切を null のままにし、画面では「公告で確認」と出す。
_DEADLINE_RE = re.compile(
    r"期限\s*[：:]\s*((?:20\d\d|令和\s*\d+)\s*年\s*\d+\s*月\s*\d+\s*日)\s*(?:[（(][^）)]{1,3}[）)])?\s*(\d{1,2})?\s*(?:時|:)?\s*(\d{1,2})?")


def extract_deadline(text: str) -> tuple[str | None, str | None]:
    t = re.sub(r"[ \t　]+", " ", text.translate(str.maketrans("０１２３４５６７８９：", "0123456789:")))
    m = _DEADLINE_RE.search(t)
    if not m:
        return None, None
    d = wareki_to_iso(m.group(1).replace(" ", ""))
    if not d:
        return None, None
    hh = m.group(2)
    tm = f"{int(hh):02d}:{int(m.group(3) or 0):02d}" if hh and int(hh) < 24 else None
    return d, tm


def fill_deadlines(items: dict, limit: int = 30) -> int:
    try:
        from pypdf import PdfReader
    except ImportError:
        print("WARN pypdf が無いので締切を読めません", file=sys.stderr)
        return 0
    import io
    n = 0
    for it in sorted(items.values(), key=lambda x: x.get("issued") or "", reverse=True):
        if n >= limit:
            break
        if it.get("deadline_checked") or it.get("source") != "jaxa" or not str(it.get("url", "")).endswith(".pdf"):
            continue
        n += 1
        try:
            r = requests.get(it["url"], timeout=config.HTTP_TIMEOUT, headers={"User-Agent": config.USER_AGENT})
            r.raise_for_status()
            text = "".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages[:6])
            d, tm = extract_deadline(text)
            it["deadline"] = d
            it["deadline_time"] = tm
            it["deadline_checked"] = True
        except Exception as e:  # noqa: BLE001
            print(f"  deadline FAIL {it['url']}: {e}", file=sys.stderr)
        time.sleep(1)
    return n


def main_with_deadlines() -> int:
    rc = main()
    store = _load("procurement.json", {"items": {}})
    n = fill_deadlines(store["items"])
    if n:
        _save("procurement.json", store)
    found = sum(1 for i in store["items"].values() if i.get("deadline"))
    print(f"deadlines: checked+={n} with_deadline={found}")
    return rc


if __name__ == "__main__":
    sys.exit(main_with_deadlines())
