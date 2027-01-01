"""衛星等の公開データを目的別に選び、現地での利用事例と区別して参照する。"""
from __future__ import annotations

from collections import Counter
from urllib.parse import urlparse

from . import industry, research

PATH = "industry/data/"
# データの画素間隔を例に使う。SARの分解能と配信画像の格子幅は混同しない。
STEPS = [
    (10, "sentinel-2", "Sentinel-2の赤・緑・青など"),
    (30, "landsat-hls", "Landsat由来のHLS L30"),
    (250, "jma-sst", "しきさいの海面水温（約250m）"),
    (5000, "jaxa-lst", "しきさいの地表面温度（約5km）"),
]


def prepare(cases, articles):
    source = industry.read("earth_data")
    rows = source["paths"]
    research.validate(rows, source["checked"])
    by = {r["id"]: r for r in rows}
    uses = {c["id"]: c for c in cases["rows"]}
    for row in rows:
        if not row["terms"] or not row["sources"] or not row["steps"] or not row["cannot"]:
            raise ValueError(row["id"] + " 閲覧条件・手順・限界")
        for ref in (row["get"], *row["terms"], *row["sources"]):
            link = urlparse(ref["url"])
            if link.scheme != "https" or not link.hostname or not ref["label"]:
                raise ValueError(row["id"] + " 資料のリンク")
        if not all(row["time"][k] for k in ("observation", "delivery", "shown")):
            raise ValueError(row["id"] + " 観測間隔・配信時期・表示例")
        row["related"] = []
        row["search"] = " ".join(row[k] for k in ("title", "purpose", "field", "operator", "category", "satellite",
                                                  "product", "observes", "words", "short"))
        if row["id"] not in ("tourism-flow", "gsi-photo"):
            row["search"] += " 地球観測 衛星データ 衛星観測 リモートセンシング"
    for mapping in source["examples"]:
        case = uses[mapping["case"]]
        for i, key in enumerate(mapping["examples"]):
            record = by[key]
            if i == 0:
                case["sample"] = {"id": key, "short": record["short"]}
            record["related"].append(dict(id=case["id"], title=case["user"], note=mapping["note"]))
    steps = [dict(id=by[key]["id"], m=step, text=caption) for step, key, caption in STEPS]
    return dict(key="earth", path=PATH, title="衛星データの入手先", rows=rows,
                meta="衛星データの入手先と使い方｜無料で見られる地図・衛星画像と解像度の比較｜UCHU",
                description="使いたい目的から地球観測データを選び、提供元の地図で実物を試せます。雲、海面水温、地盤沈下、農地、"
                            "森林、夜間光などの見方、閲覧とダウンロードの違い、撮影時期と画素の大きさを比較。",
                image=articles["landsat-9-bear-river-ndvi"]["img"], checked=source["checked"], steps=steps,
                fields=Counter(r["field"] for r in rows), access=Counter(r["access"] for r in rows),
                keywords="衛星データ 衛星写真 衛星画像 無料 商用利用 閲覧 ダウンロード 取得 入手先 探し方 どこで見る "
                         "地球観測 リモートセンシング リモセン データ活用 観測衛星 衛星データ利用 オープンデータ")
