"""JAXAの公表表から作った期間別集計と、用途別に選んだ事例を読み込む。"""
from __future__ import annotations

from bisect import bisect_right
from datetime import date

from .industry import read


def load(companies: list[dict]) -> dict:
    data = read("award_examples")
    labels = ["300万円未満", "300万〜500万円未満", "500万〜1,000万円未満", "1,000万〜3,000万円未満",
              "3,000万〜5,000万円未満", "5,000万〜1億円未満", "1億円以上"]
    periods = data["summary"]
    overall = periods["all"]
    limits = [n * 10000 for n in data["limits"]]
    if sum(data[k] for k in ("change", "unit", "zero")) + overall["count"] != data["rows"]:
        raise ValueError("契約情報全体の行数が一致しません")
    if any(len(p["bands"]) != len(labels) or sum(p["bands"]) != p["count"] for p in periods.values()):
        raise ValueError("期間別の行数が一致しません")
    for i, total in enumerate(overall["bands"]):
        if sum(v["bands"][i] for k, v in periods.items() if k != "all") != total:
            raise ValueError("金額帯別の行数が一致しません")
    ids, registered = set(), {c["id"]: c for c in companies}
    for row in data["examples"]:
        num = row["id"]
        if num in ids or not 0 < num <= data["rows"] or row["price"] <= 0:
            raise ValueError("契約事例の番号・金額が不正です")
        ids.add(num)
        if not data["first"] <= row["date"] <= data["last"]:
            raise ValueError("契約事例が集計期間外です")
        row.update(label=data["categories"][row["category"]], month=date.fromisoformat(row["date"]).month,
                   band=bisect_right(limits, row["price"]), amount=f"{row['price']:,}円",
                   source=data["url"] + "#page=" + str(row["page"]))
        if "company" in row:
            c = registered[row["company"]]
            c.setdefault("contracts", []).append(row)
            c["keywords"] += " " + row["work"]
    data["examples"].sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    data.update(labels=labels, parties=len({r["party"] for r in data["examples"]}),
                total=len(data["examples"]), below=sum(overall["bands"][:3]))
    return data
