"""文科省の宇宙SBIR。審査結果を公表順に適用し、旧上限の二重計上を防ぐ。"""
from __future__ import annotations

import csv
import re
from datetime import date
from urllib.parse import urlparse

from . import config, industry, research, statistics_index

PATH = "industry/sbir/"
FILE = PATH + "sbir-events.csv"
HEADERS = ["公表日", "事業テーマ", "代表企業", "段階", "区分", "今回の記載額（百万円）",
           "改定前の上限（百万円）", "公表済み上限の増分（百万円）", "当該段階の上限と追加配分の合計（百万円）",
           "同社の全段階の公表済み上限と追加配分の合計（百万円）", "審査結果・注意点", "文科省の発表", "補足資料", "確認日", "UCHU"]
SUMMARY = ["公表日まで", "事業テーマ", "代表企業", "第1段階（百万円）", "第2段階（百万円）", "第3段階（百万円）",
           "上限と追加配分の単純合計（百万円）", "最後の公表日", "最後の審査結果・注意点", "文科省の発表", "確認日", "UCHU"]


def oku(million):
    """百万円から億円へ。計算は整数で行い、未公表はゼロと区別する。"""
    if million is None:
        return "—"
    whole, part = divmod(abs(million), 100)
    num = f"{whole}.{part:02d}".rstrip("0").rstrip(".")
    return ("−" if million < 0 else "") + num


def snapshot(cap, extra):
    return [c + e if c is not None else None for c, e in zip(cap, extra)]


def apply(row, event, gate):
    k = row["id"]
    phase, kind, amount = event["phase"], event["kind"], event.get("million")
    cap, extra = row["caps"], row["extra"]
    active = sum(v is not None for v in cap)
    if (type(phase) is not int or not 1 <= phase <= 3 or not event["note"]
            or kind not in ("上限", "追加", "改定", "審査") or phase != active + (kind == "上限")):
        raise ValueError(k + " 段階または区分が不正")
    if kind == "審査":
        if "million" in event:
            raise ValueError(k + " 金額のない審査に配分額あり")
    elif type(amount) is not int or amount <= 0:
        raise ValueError(k + " 配分額は百万円単位の正の整数")
    idx = phase - 1
    old = cap[idx] if kind == "改定" else None
    if kind == "改定" and amount == old:
        raise ValueError(k + " 改定額に変化なし")
    if kind in ("上限", "改定"):
        cap[idx] = amount
    elif kind == "追加":
        extra[idx] += amount
    new = snapshot(cap, extra)
    total = sum(v or 0 for v in new)
    delta = total - row["total"] if kind != "審査" else None
    info = dict(event, date=gate["date"], url=gate["url"], more=gate.get("more", ""), old=old, total=total, current=new[idx], delta=delta,
                amount=oku(amount), previous=oku(old), increase=oku(delta), subtotal=oku(new[idx]), overall=oku(total))
    row["history"].append(info)
    row.update(total=total, values=new)


def ledger(doc):
    rows = {}
    for co in doc["companies"]:
        k = co["id"]
        if k in rows or not re.fullmatch("[a-z0-9-]+", k):
            raise ValueError(k + " 企業ID")
        rows[k] = dict(co, title=co["name"], history=[], total=0, caps=[None]*3, extra=[0]*3)
    dates = []
    for gate in doc["gates"]:
        when = gate["date"]
        if (date.fromisoformat(when) > date.fromisoformat(doc["checked"]) or dates and when <= dates[-1]
                or any(urlparse(gate[k])[:2] != ("https", "www.mext.go.jp") for k in ("url", "more") if k in gate)
                or not gate["events"]):
            raise ValueError(when + " 審査結果の公表日・出典")
        dates.append(when)
        seen = set()
        for event in gate["events"]:
            k = event["id"]
            if k in seen or k not in rows:
                raise ValueError(when + " 企業の重複または未登録 " + k)
            seen.add(k)
            apply(rows[k], event, gate)
        if any(not r["history"] for r in rows.values()):
            raise ValueError("最初の採択発表に掲載されていない企業")
    if not dates or not rows:
        raise ValueError("採択・審査の記録がありません")
    return list(rows.values())


def prepare(firms, articles):
    doc = industry.read("sbir")
    rows = ledger(doc)
    scale = max(h["total"] for r in rows for h in r["history"])
    events = []
    for r in rows:
        if r.get("profile", True):
            r["company"] = firms[r["id"]]["name"]
        r["link"] = config.SITE_BASE_URL + "/" + PATH + "#" + r["id"]
        r["overall"] = oku(r["total"])
        r["parts"] = [dict(value=oku(v), width=round(100*(v or 0)/scale, 3)) for v in r["values"]]
        for e in r["history"]:
            events.append(dict(e, name=r["name"], field=r["field"], link=r["link"]))
    most_recent = doc["gates"][-1]
    title = "宇宙分野のSBIR採択と交付上限"
    desc = (f"民間ロケットとスペースデブリ低減の実証に採択された{len(rows)}社を比較。"
            "文部科学省の発表日ごとに、各社の交付上限がどの審査でいくら変わったかを追えます。")
    data = statistics_index.schema(title, desc, PATH+"#method", [("採択・審査の全履歴", FILE)],
        [g["url"] for g in doc["gates"]], ["代表企業", "事業の段階", "交付上限", "改定前の上限", "追加配分額"])
    return dict(path=PATH, key="sbir", title=title, description=desc, checked=doc["checked"],
                image=research.cover(articles, "space-startup-approach"), rows=rows,
                meta="宇宙SBIRの採択企業別・交付上限額｜ロケットとデブリ低減の実証補助金｜UCHU",
                gates=doc["gates"], latest=most_recent, overview=doc["overview"], scale=scale, file=FILE,
                events=sorted(events, key=lambda e:e["date"]), headers=SUMMARY, datasets=[data])


def index(page, add):
    add("実証補助金", page["title"], PATH, page["description"],
        "宇宙系 企業 会社 金額 採択企業 採択額 一覧 配分額 大型実証補助金 大規模技術実証事業 "
        "フェーズ3基金 SBIR 中小企業イノベーション創出推進事業 ステージゲート審査 支援 開発 国")
    for row in page["rows"]:
        add("実証補助金", row["name"]+"のSBIR交付上限", PATH+"#"+row["id"],
            row["field"]+" ／ "+row["plan"], " 宇宙 採択 補助金 追加配分 開発 審査 実証 " + row["id"])


def write(page):
    path = config.DIST_DIR / FILE
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        for e in page["events"]:
            writer.writerow([e["date"], e["field"], e["name"], e["phase"], e["kind"], e.get("million"),
                             e["old"], e["delta"], e["current"], e["total"], e["note"], e["url"], e["more"], page["checked"], e["link"]])
