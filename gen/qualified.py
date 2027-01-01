"""JAXAの公開一覧を品種・製造者・有効期限別に集計する。行数は製品数ではない。"""
from __future__ import annotations

from collections import Counter
import csv
from datetime import date
import re

from . import config, industry, statistics_index


PATH = "industry/parts/"
FILE = PATH + "manufacturers.csv"


def prepare(page):
    data = industry.read("qualified_suppliers")
    source, summary = data["source"], data["summary"]
    groups = data["groups"]
    if (date.fromisoformat(data["edition"]) > date.fromisoformat(data["checked"])
            or data["checked"] != page["checked"] or page["path"] != PATH
            or not all(link.startswith("https://ssl.tksc.jaxa.jp/") for link in (source, summary))
            or len({g["id"] for g in groups}) != len(groups)
            or len({g["group"] for g in groups}) != len(groups)):
        raise ValueError("認定部品の集計単位と出典")
    names, total, missing, count = Counter(), 0, 0, 0
    for group in groups:
        if (not re.fullmatch("[a-z]+",group["id"]) or not group["rows"] or not group["group"]
                or not 2 <= group["page"] <= 7):
            raise ValueError("認定品種・掲載ページ")
        entries = set()
        group["total"] = 0
        group["url"] = summary+"#page="+str(group["page"])
        for row in group["rows"]:
            key = (row["name"],row["expiry"])
            value = row["count"]
            if key in entries or not row["name"] or type(value) is not int or value < 1:
                raise ValueError("メーカー・有効期限別の行数")
            if row["expiry"]:
                date.fromisoformat(row["expiry"])
            else:
                missing += value
            entries.add(key)
            count += 1
            total += value
            group["total"] += value
            names[row["name"]] += value
        group["n"] = len({row["name"] for row in group["rows"]})
    if total != data["items"]:
        raise ValueError("認定部品の公開行数")
    data.update(file=FILE, path=PATH+"#by-maker", title="JAXA認定部品の品種別メーカー",
                makers=sorted(names), missing=missing, count=count,
                peak=max(g["total"] for g in groups))
    page["qualified"] = data
    page["datasets"].append(statistics_index.schema(data["title"],
        "公開一覧を品種・メーカー名・有効期限ごとに集計。認定の有効期限と最終受注期限は異なります。",
        data["path"], [("メーカー別の集計",FILE)], [source,summary],
        ["品種","認定メーカー","認定の有効期限","掲載行数"]))


def write(data):
    with (config.DIST_DIR/FILE).open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["品種","認定メーカー","有効期限（一覧の表示）","掲載行数","集計上の注意",
                    "出典（ウェブ版）","同品種の参考ページ（PDF）","PDF更新日","ウェブ版確認日","UCHU"])
        for group in data["groups"]:
            for row in group["rows"]:
                w.writerow([group["group"],row["name"],row["expiry"],row["count"],
                    "ウェブ版の掲載行数。期限の空欄は原表どおり。発注の可否と最終受注期限は別途照会。",
                    data["source"],group["url"],data["edition"],data["checked"],
                    config.SITE_BASE_URL+"/"+data["path"]])
