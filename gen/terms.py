"""仕事の言葉を、仕様書・実例・調達方法を読む入口につなげる。"""
from __future__ import annotations

from collections import Counter

from . import config, industry, research

PATH = "industry/terms/"


def prepare(articles):
    guide = industry.read("industry_terms")
    groups = {g["id"]:g for g in guide["groups"]}
    rows = guide["rows"]
    glossary = {r["id"]:r for r in rows}
    counts = Counter(r["topic"] for r in rows)
    labels = {r["label"] for r in rows}
    if len(labels)!=len(rows) or len(groups)!=len(guide["groups"]) or set(groups)!=set(counts):
        raise ValueError("宇宙用語集の分類・見出し語")
    for group in groups.values():
        group["n"] = counts[group["id"]]
        group["title"] = group["question"]
        group["words"] = [glossary[k]["label"] for k in group["links"]]
    for r in rows:
        r["ref"],r["url"] = guide["sources"][r["source"]]
        r["title"] = r["label"]+"（"+r["name"]+"）"
        r["section"] = groups[r["topic"]]["name"]
        r["related"] = [(k,glossary[k]["label"]) for k in r["also"]]
        if (r["id"] in r["also"] or len(set(r["also"]))!=len(r["also"])
                or not r["link"].startswith(("guide/","industry/","nyusatsu/","kigyo/","products/"))
                or not all(r[key] for key in ("label","definition","question","name","caption"))):
            raise ValueError("宇宙用語集の説明・関連情報 " + r["id"])
        r["search"] = " ".join([r["english"],r["keywords"],r["section"]])
    research.validate(rows,guide["checked"])
    title="宇宙産業の用語集"
    desc=(f"GPSとGNSS、衛星の周回と再訪、試作機と実機の違いは？　宇宙産業の用語・略語{len(rows)}項目を、"
          "公的機関の資料と実際の契約、開発課題、機器の選定例で解説。発注や商談で確かめたい質問も掲載します。")
    url = config.SITE_BASE_URL + "/" + PATH
    vocabulary = {"@context":"https://schema.org","@type":"DefinedTermSet","name":title,
                  "@id":url+"#terms","inLanguage":"ja","url":url,"description":desc,
                  "hasDefinedTerm":[{"@type":"DefinedTerm","name":r["label"],"url":url+"#"+r["id"],
                                     "alternateName":[s for s in (r["name"],r["english"]) if s and s!=r["label"]],
                                     "description":r["definition"]} for r in rows]}
    photo = articles["satellite-interface-standard"]["img"].copy()
    photo["caption"] = photo["caption"].removesuffix("今回の採択事業とは別の機体です。")
    return dict(key="terms", title=title, path=PATH, rows=rows, groups=groups,
                meta=title+"｜衛星・測位・試験・調達の略語を実例で調べる｜UCHU", description=desc,
                image=photo, checked=guide["checked"],
                datasets=[vocabulary])
