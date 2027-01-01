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
        company["sales_label"] = ("持株会社" if r["group"] else "宇宙事業" if r["segment"] else "連結") + "の売上・損益と受注"
        sectors[r["sector"]].setdefault("sales", []).append(r)
        for prop in ("value","prior","subsidy"):
            if prop in r:
                if type(r[prop]) != int or r[prop] < 0:
                    raise ValueError("公表額の数値 " + r["id"])
                r[prop+"_oku"] = display(r[prop], r["unit"])
        urls = [r["ir"],r["url"],r["op_url"],r["backlog_url"],*(x[1] for x in r["refs"])]
        if type(r["operating"])!=int or not r["basis"]:
            raise ValueError("営業損益と受注の集計範囲 " + r["id"])
        r["op_oku"] = display(r["operating"],r["unit"])
        if r["backlog"] is not None:
            if type(r["backlog"])!=int or r["backlog"] < 0:
                raise ValueError("期末受注残 " + r["id"])
            r["backlog_oku"] = display(r["backlog"],r["unit"])
        elif "followup" in r or not r["segment"]:
            raise ValueError("受注残の未開示 " + r["id"])
        if "followup" in r:
            u = r["followup"]
            published = date.fromisoformat(u["published"])
            if not pub<=published<=checked or not u["note"] or not u["refs"]:
                raise ValueError("通期後の補足資料 " + r["id"])
            urls.extend(x[1] for x in u["refs"])
            has_fields = [k in u for k in ("day","unit","amount")]
            if any(has_fields):
                if not all(has_fields) or type(u["amount"])!=int or u["amount"]<0 or not (
                        end<date.fromisoformat(u["day"])<=published):
                    raise ValueError("通期後の受注残・基準日 " + r["id"])
                u["oku"] = display(u["amount"],u["unit"])
        if "metric" in r:
            m = r["metric"]
            m["oku"] = display(m["value"], m["unit"])
            urls.append(m["url"])
        if any(urlparse(u).scheme != "https" or not urlparse(u).netloc for u in urls):
            raise ValueError("決算資料の出典 " + r["id"])
    return dict(key="sales",path=PATH,title="宇宙企業の売上・営業損益・受注残",rows=rows,
                checked=doc["checked"], image=articles["space-market-structure"]["img"],
                meta="宇宙企業6社の売上・営業損益と受注残｜決算書で見る宇宙ビジネス｜UCHU",
                description="ispace、アストロスケール、QPS、Synspective、アクセルスペースの連結売上・補助金・営業損益・期末受注残を比較。"
                            "スカパーJSATの宇宙事業も紹介。2025年12月期から2026年5月期の通期決算とその後の発表から、受注残の定義と内訳を解説。")


def write(sales):
    with (config.DIST_DIR / PATH / "sales.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["企業", "集計範囲", "会計基準", "期首", "期末", "売上の名称", "表示単位", "当期", "前期",
                         "別掲項目", "別掲項目の額（売上外）", "会社の指標", "指標の単位", "指標の額", "決算資料",
                         "指標の出典", "事業内訳の出典", "補足",
                         "通期営業損益（表示単位、損失は負）", "期末受注残（表示単位）", "受注残の範囲",
                         "営業損益の出典", "期末受注残の出典", "通期後の公表日", "通期後の受注残基準日",
                         "通期後の受注残", "通期後の単位", "通期後の注意点", "通期後の資料", "資料確認", "UCHU", "IR情報一覧"])
        for r in sales["rows"]:
            m = r.get("metric", {})
            u = r.get("followup", {})
            writer.writerow([r["title"], r["scope"], r["standard"], r["start"], r["end"], r["label"], r["unit"],
                             r["value"], r.get("prior"), r.get("sub_label"), r.get("subsidy"), m.get("label"),
                             m.get("unit"), m.get("value"), r["url"], m.get("url"), r["refs"][0][1], r["note"],
                             r["operating"], r["backlog"], r["basis"], r["op_url"], r["backlog_url"],
                             u.get("published"), u.get("day"), u.get("amount"), u.get("unit"), u.get("note"),
                             " ".join(x[1] for x in u.get("refs", [])),
                             sales["checked"], config.SITE_BASE_URL + "/" + PATH + "#" + r["id"], r["ir"]])
