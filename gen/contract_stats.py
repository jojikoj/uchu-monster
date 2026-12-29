"""同じ日付で切った様式3-3の独自集計。原表の転載や名寄せはしない。"""
from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import StringIO

from . import config
from .industry import read

PATH = "nyusatsu/statistics/"
PERIODS = {"all": "4月1日〜10月30日", "to_sep": "4月1日〜9月30日", "non_april": "5月1日〜10月30日",
           **{str(i): f"{i}月" + ("（30日まで）" if i == 10 else "") for i in range(4, 11)}}
MONTHS = {k: range(4 if k != "non_april" else 5, 10 if k == "to_sep" else 11)
          for k in ("all", "to_sep", "non_april")}
COLUMNS = ["rows", "change", "unit", "zero", "negative", "count", "comprehensive"]
NAME = "JAXAの物品・役務の契約金額分布（2022〜2026年の各4月1日〜10月30日）"


def validate(year: str, summary: dict) -> None:
    def ensure(condition: bool) -> None:
        if not condition:
            raise ValueError(f"{year}年の契約集計で月別・金額別の内訳が一致しません")

    ensure(PERIODS.keys() == summary.keys())
    for key, values in summary.items():
        counts = [values[k] for k in COLUMNS] + values["bands"]
        ensure(all(isinstance(n, int) and n >= 0 for n in counts))
        ensure(values["count"] > 0 and values["comprehensive"] <= values["count"])
        ensure(values["rows"] == sum(values[c] for c in COLUMNS[1:6]))
        ensure(len(values["bands"]) == 7 and sum(values["bands"]) == values["count"])
        # 2行の平均が50銭単位になる場合は切り捨てない。
        ensure(values["median"] > 0 and (values["median"] * 2) % 1 == 0)
        if values["count"] % 2:
            ensure(values["median"] % 1 == 0)
        if key in MONTHS:
            parts = [summary[str(i)] for i in MONTHS[key]]
            for col in COLUMNS:
                ensure(values[col] == sum(p[col] for p in parts))
            ensure(values["bands"] == [sum(band) for band in zip(*(p["bands"] for p in parts))])


def load(contracts: dict) -> dict:
    years = read("contract_periods")
    if set(years) != {str(n) for n in range(2022, 2027)}:
        raise ValueError("比較年を確認してください")
    for year, data in years.items():
        validate(year, data["periods"])
        for values in data["periods"].values():
            values["below"] = sum(values["bands"][:3])
            values["price"] = values["count"] - values["comprehensive"]
            values["ratio"] = str((Decimal(values["below"] * 100) / values["count"]).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP))
    for period, values in contracts["summary"].items():
        for key in ("count", "bands", "median"):
            if values[key] != years["2026"]["periods"][period][key]:
                raise ValueError("2026年の公表事例と5年比較で集計が異なります")
    stats = {k: sum(t["periods"]["all"][k] for t in years.values()) for k in COLUMNS}
    files = [{"url": PATH + "uchu-jaxa-" + slug + "-2022-2026.csv", "title": title,
              "keys": [k for k in PERIODS if (k in MONTHS) == (slug == "periods")]}
             for slug, title in (("monthly", "月別集計"), ("periods", "期間別集計"))]
    for doc in files:
        doc["rows"] = len(doc["keys"]) * len(years)
    description = (f"JAXAの競争入札の公表表（様式3-3）を各年4月1日〜10月30日で比較。"
                   f"{stats['rows']:,}行から変更・単価契約などを除いた{stats['count']:,}行について、"
                   "契約金額の中央値、1,000万円未満の割合、金額帯別の行数を月別・期間別に掲載。CSVでダウンロードできます。")
    return dict(name=NAME, years=years, stats=stats, periods=PERIODS, files=files, description=description,
                checked=contracts["checked"], labels=contracts["labels"], page=PATH)


def export(data: dict, doc: dict) -> str:
    rows = StringIO(newline="")
    writer = csv.writer(rows)
    writer.writerow(["年度", "契約日_開始", "契約日_終了", "期間", "原表行数", "除外_変更契約", "除外_残りの単価契約",
                     "除外_残りの0円", "除外_残りの負額", "対象行数", "金額中央値_円", "1000万円未満_行",
                     "1000万円未満_割合パーセント", "価格評価_行", "総合評価_行", *[s + "_行" for s in data["labels"]],
                     "出典", "原表URL", "集計", "資料確認日", "集計手順URL"])
    for year, values in data["years"].items():
        for key in doc["keys"]:
            v = values["periods"][key]
            months = MONTHS[key] if key in MONTHS else [int(key)]
            start = date(int(year), months[0], 1)
            end = date(int(year), months[-1], 31 if months[-1] in (5, 7, 8) else 30)
            writer.writerow([year, start, end, PERIODS[key], *[v[c] for c in COLUMNS[:6]],
                             v["median"], v["below"], v["ratio"], v["price"], v["comprehensive"], *v["bands"],
                             f"JAXA {year}年度契約情報 様式3-3", values["url"], "UCHU編集部", data["checked"],
                             config.SITE_BASE_URL + "/" + PATH + "#method"])
    return rows.getvalue()


def write(data: dict) -> None:
    for doc in data["files"]:
        path = config.DIST_DIR / doc["url"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(export(data, doc).encode("utf-8-sig"))


def schema(data: dict) -> dict:
    base = config.SITE_BASE_URL + "/"
    url = base + PATH
    return {
        "@context": "https://schema.org", "@type": "Dataset", "name": NAME, "url": url,
        "description": data["description"], "inLanguage": "ja", "isAccessibleForFree": True,
        "creator": {"@type": "Organization", "name": "UCHU編集部", "url": base + "about/"},
        "publisher": {"@type": "Organization", "name": config.COMPANY_NAME, "url": config.COMPANY_URL},
        "temporalCoverage": [f"{y}-04-01/{y}-10-30" for y in data["years"]],
        "isBasedOn": [item["url"] for item in data["years"].values()],
        "measurementTechnique": url + "#method",
        "variableMeasured": ["契約金額の中央値（円）", "契約行数", "1,000万円未満の割合（%）", "金額帯別の行数", "評価方式別の行数"],
        "distribution": [{"@type": "DataDownload", "name": f["title"], "encodingFormat": "text/csv",
                          "contentUrl": base + f["url"]} for f in data["files"]]
    }
