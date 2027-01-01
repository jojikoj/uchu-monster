"""決算短信の表示単位を保存し、連結売上と参考セグメントを分ける。"""
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlparse

from . import config, industry, research

PATH = "industry/sales/"
SCALE = {"千円": 1000, "百万円": 1000000}


def display(amount, unit):
    converted = Decimal(amount * SCALE[unit]) / 10**8
    return f'{converted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):,.2f}'


def prepare(firms, sectors, articles):
    doc = industry.read("business_sales")
    rows = doc["rows"]
    research.validate(rows, doc["checked"])
    for r in rows:
        start, end, pub, checked = map(date.fromisoformat,
                (r["start"], r["end"], r["published"], doc["checked"]))
        if not (start < end <= pub <= checked and (end-start).days in (364,365)):
            raise ValueError("通期と公表日 " + r["id"])
        r["term"] = f"{end.year}年{end.month}月期"
        r["scope"] = "宇宙事業・外部顧客向け" if r["segment"] else "連結"
        company = firms[r["firm"]]
        r["firm_name"] = company["name"]
        r["projects"] = company.get("projects", [])
        company["sales"] = r["id"]
        company["sales_label"] = ("持株会社" if r["group"] else "宇宙事業" if r["segment"] else "連結") + "の売上と内訳"
        sectors[r["sector"]].setdefault("sales", []).append(r)
        for prop in ("value","prior","subsidy"):
            if prop in r:
                if type(r[prop]) != int or r[prop] < 0:
                    raise ValueError("公表額の数値 " + r["id"])
                r[prop+"_oku"] = display(r[prop], r["unit"])
        urls = [r["url"], *(x[1] for x in r["refs"])]
        if "metric" in r:
            m = r["metric"]
            m["oku"] = display(m["value"], m["unit"])
            urls.append(m["url"])
        if any(urlparse(u).scheme != "https" or not urlparse(u).netloc for u in urls):
            raise ValueError("決算資料の出典 " + r["id"])
    return dict(key="sales",path=PATH,title="宇宙企業は何を売っている？",rows=rows,
                checked=doc["checked"], image=articles["space-market-structure"]["img"],
                meta="宇宙企業6社の売上と事業の内訳｜決算書で見る宇宙ビジネス｜UCHU",
                description="ispace、アストロスケール、QPS、Synspective、アクセルスペースの連結売上と補助金を区別し、"
                            "スカパーJSATの宇宙事業も紹介。2025年12月期から2026年5月期までの通期決算と内訳を原資料へリンク。")


def write(sales):
    with (config.DIST_DIR / PATH / "sales.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["企業", "集計範囲", "会計基準", "期首", "期末", "売上の名称", "表示単位", "当期", "前期",
                         "別掲項目", "別掲項目の額（売上外）", "会社の指標", "指標の単位", "指標の額", "決算資料",
                         "指標の出典", "事業内訳の出典", "補足", "資料確認", "UCHU"])
        for r in sales["rows"]:
            m = r.get("metric", {})
            writer.writerow([r["title"], r["scope"], r["standard"], r["start"], r["end"], r["label"], r["unit"],
                             r["value"], r.get("prior"), r.get("sub_label"), r.get("subsidy"), m.get("label"),
                             m.get("unit"), m.get("value"), r["url"], m.get("url"), r["refs"][0][1], r["note"],
                             sales["checked"], config.SITE_BASE_URL + "/" + PATH + "#" + r["id"]])
