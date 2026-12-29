"""企業・参入ガイド・公募・打ち上げを同じデータからページと検索に出す。"""
from __future__ import annotations

import html
import json
import re

from . import config


def read(name: str) -> dict:
    return json.loads((config.CONTENT_DIR / (name + ".json")).read_text(encoding="utf-8"))


# 都道府県は本社・拠点の所在地から取得。受注地域や製造現場の所在地は推定しない。
PREFS = ("北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 "
         "新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 "
         "奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 "
         "熊本県 大分県 宮崎県 鹿児島県 沖縄県").split()
ROUTE_TYPES = {"product": "製品・サービスの相談", "test": "試験・設備の相談", "offer": "技術・製品の提案", "partner": "共同研究・支援", "policy": "調達方針",
               "procedure": "取引開始手続き", "sourcing": "間接材の調達相談", "buy": "購入手順・概算費用", "general": "一般問い合わせ"}


def directory() -> dict:
    categories = read("kigyo_categories")["categories"]
    editors = read("category_briefs")
    names = {c["id"]: c["name"] for c in categories}
    locations, contacts = read("company_locations"), read("supplier_contacts")
    companies = []
    ids = set()
    for filename in ("companies", "suppliers"):
        data = read(filename)
        for c in data["companies"]:
            key = c["id"]
            if key in ids or not re.fullmatch(r"[a-z0-9-]+", key):
                raise ValueError("会社IDの重複・形式 " + key)
            ids.add(key)
            loc = locations["offices"].get(key)
            area = loc["area"] if loc else ""
            if loc:
                loc.setdefault("checked", locations["checked"])
            contact = contacts["contacts"].get(key)
            if contact:
                contact.setdefault("checked", contacts["checked"])
                contact["kinds"] = [contact["kind"], *contact.get("also", [])]
                contact["type"] = " ".join(ROUTE_TYPES[k] for k in contact["kinds"])
                if len(set(contact["kinds"])) != len(contact["kinds"]) or not contact["url"].startswith("https://"):
                    raise ValueError("窓口を確認してください " + key)
            c.update(office=loc, prefectures=[pref for pref in PREFS if any(city.startswith(pref) for city in area.split("・"))], contact=contact,
                     checked=c.get("checked", data["checked"]))
            c["fields"] = " ".join(names[t] for t in c["categories"])
            c["keywords"] = " ".join(filter(None, [c["name"], c.get("name_en"), c.get("aliases"), area,
                                     " ".join(c["products"]), c["what"], c["fields"],
                                     " ".join([contact["label"], contact["type"], contact["note"]]) if contact else ""]))
            companies.append(c)
    if contacts["contacts"].keys() - ids or locations["offices"].keys() - ids:
        raise ValueError("企業情報の参照先を確認してください")
    companies.sort(key=lambda c: (c.get("name_en") or c["name"]).casefold())
    for cat in categories:
        members = [x for x in companies if cat["id"] in x["categories"]]
        cat.update(members=members, n=len(members), brief=editors[cat["id"]])
    def check_dates(kind):
        dates = sorted({x[kind]["checked"] for x in companies if x[kind]})
        return "〜".join([dates[0], dates[-1]]) if len(dates) > 1 else "".join(dates)

    return dict(companies=companies, total=len(companies), cats=categories, names=names,
                office_date=check_dates("office"), contact_date=check_dates("contact"),
                contact_types=ROUTE_TYPES, prefs=PREFS,
                offers=sum(1 for x in companies if x["contact"] and "offer" in x["contact"]["kinds"]))


def catalog(companies: list[dict]) -> dict:
    """型番と開発事例を別の区分にする。同名の仕様だけが比較表の同じ行に入る。"""
    source = read("products")
    makers = {c["id"]: c for c in companies}
    rows, by_id, examples = [], {}, []
    for c in companies:
        c["catalog"] = []
    for entry in source["items"]:
        key = entry["id"]
        if key in by_id or not re.fullmatch("[a-z0-9-]+", key):
            raise ValueError("製品IDを確認してください " + key)
        maker = makers[entry["company"]]
        group = source["groups"][entry["group"]]
        specs = entry["specs"]
        if not specs or not entry["ask"] or not entry["url"].startswith("https://"):
            raise ValueError("製品の出典と仕様を確認してください " + key)
        if entry["kind"] not in {"製品", "開発・採用例", "加工技術"}:
            raise ValueError("製品区分を確認してください " + key)
        entry.update(brand=maker["name"], brand_en=maker.get("name_en", ""), label=group, area=maker["office"],
                     prefectures=maker["prefectures"], checked=entry.get("checked", source["checked"]))
        entry["summary"] = "、".join(k + " " + v for k, v in specs.items())
        entry["keywords"] = " ".join(filter(None, [maker["name"], maker.get("name_en"), entry.get("aliases"), group, entry["kind"],
                                     entry["use"], entry["summary"], entry["note"] if "note" in entry else "",
                                     maker["office"]["area"] if maker["office"] else "", "宇宙 部品"]))
        by_id[key] = entry
        rows.append(entry)
        maker["catalog"].append({"name": entry["name"], "id": key, "group": entry["group"], "label": group})
        entry.setdefault("aliases", "")
        maker["keywords"] += " " + entry["name"]
    for label, *ids in source["examples"]:
        if not 2 <= len(ids) <= 4 or len(set(ids)) != len(ids):
            raise ValueError("比較例を確認してください " + label)
        examples.append(dict(label=label, ids=ids, names=[by_id[j]["name"] for j in ids],
                             groups=list(dict.fromkeys(by_id[j]["group"] for j in ids))))
    return dict(rows=rows, examples=examples, groups=source["groups"], total=len(rows), checked=source["checked"],
                makers=sum(bool(c["catalog"]) for c in companies),
                prefs=[p for p in PREFS if any(p in r["prefectures"] for r in rows)])



def connect_guides(guides: list[dict]) -> dict:
    meta = read("guide_topics")
    articles = {g["slug"]: g for g in guides}
    topics = meta["topics"]
    for g in guides:
        key, title, *other = meta["articles"].get(g["slug"], ["news", g["h1"]])
        if key == "news":
            topics.setdefault(key, dict(name="ニュース解説", intro="最新の動きを知る", link="/guide/", label="ガイドの一覧へ"))
        g.update(topic=key, kind=topics[key]["name"], topic_info=topics[key], short=title, links=other)
        g["search_text"] = " ".join([g.get("keywords", ""), g["kind"], g["description"], g["lead"], title,
                                     *[html.unescape(re.sub(r"<[^>]+>", "", s)) for _, s in g["heads"]]])
    for g in guides:
        choices = g["links"] + [x["slug"] for x in guides if x["topic"] == g["topic"]] + list(articles)
        g["related"] = [articles[k] for k in dict.fromkeys(choices) if k != g["slug"] and k in articles][:3]
    return {k: dict(v, count=sum(g["topic"] == k for g in guides)) for k, v in topics.items()
            if any(g["topic"] == k for g in guides)}


def collection(title: str, path: str, entries) -> list[dict]:
    items = [{"@type": "ListItem", "position": n, "name": name, "url": f"{config.SITE_BASE_URL}/{url}"}
             for n, (name, url) in enumerate(entries, 1)]
    return [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "inLanguage": "ja",
             "url": f"{config.SITE_BASE_URL}/{path}",
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items}}]


def search_data(companies, guides, proc, jnext, sites, launches, products, contracts, selections, testing, business) -> None:
    """静的な公開情報だけを格納。検索語や比較対象をサーバーに送らない。"""
    rows = []

    def add(group, name, path, detail, words="", end=""):
        rows.append([group, name, "/" + path, detail, words, end])

    for g in guides:
        add("ガイド", g["short"], f"guide/{g['slug']}/", g["kind"], g["h1"] + " " + g["search_text"])
    for r in proc["open"] + proc["check"]:
        due = ((r.get("next_date") or "") + " " + (r.get("next_time") or "") + " " +
                   (r["next_label"] if r.get("next_date") else "期限は公告を確認")).strip()
        add("公募", r["name"], "nyusatsu/#bid-" + r["id"], due + " ・ " + r["org"],
            " ".join(filter(None, [r["category"], r.get("contract_no"), r.get("method"), r.get("qualification"),
                                   r.get("due_label"), "入札 締切 公募", r.get("eligibility")])), r["search_end"])
    for c in companies:
        hint = c["office"]["area"] + " ・ " if c["office"] else ""
        add("企業", c["name"], "kigyo/#" + c["id"], hint + "、".join(c["products"][:2]), c["keywords"])
    needs, events = business["needs"], business["matching"]
    add("ニーズ", needs["h1"], needs["path"], "北海道・長野の公開資料から、技術と条件で探す",
        "宇宙産業 商談会 ものづくり 共同開発 取引先 調達 加工 参入 技術提案")
    for x in needs["rows"]:
        add("ニーズ", x["title"], needs["path"] + "#need-" + x["id"],
            x["label"] + " ・ " + x["buyer"] + " ・ " + x["field"], "公開ニーズ " + x["search"])
    add("商談会", events["h1"], events["path"], "2027年1〜2月 ・ 参加条件と日程", events["description"])
    for e in events["events"]:
        add("商談会", e["title"], events["path"] + "#" + e["id"],
            e["city"] + " ・ " + e["first"]["when"] + " 期限", e["search"])
    for lab in testing.values():
        add("試験設備", lab["short"], lab["path"], f'{lab["count"]}件 ・ 料金・仕様・受付状況', lab["aliases"])
        for x in lab["rows"]:
            add("試験設備", x["model"] + "｜" + x["org"], lab["path"] + "#lab-" + x["id"],
                lab["subject"] + " ・ " + x["area"] + " ・ " + " / ".join(x["types"]), x["search"])
    for f in selections.values():
        add("選定表", f["short"], f["path"], f["focus"], "選定 比較 仕様 見積り " + f["search"])
    for p in products:
        add("製品・加工", p["name"], "products/#p-" + p["id"],
            " ・ ".join((p["brand"], p["kind"], p["use"])), p["keywords"])
    add("契約実績", "JAXAの契約実績と金額", "nyusatsu/results/", "2026年4〜10月 ・ 物品と役務",
        "落札 結果 契約実績 契約金額 調達 受注 企業 調べる 価格")
    add("契約実績", "JAXAの契約金額を5年比較", "nyusatsu/statistics/", "月別の中央値・金額帯・CSV",
        "2022 2023 2024 2025 2026 宇宙 入札 調達 統計 推移 過去 受注件数 価格 役務 データ")
    for x in contracts["examples"]:
        add("契約実績", x["work"], "nyusatsu/results/#record-" + str(x["id"]),
            " ・ ".join([x["date"], x["party"], x["amount"]]), x["label"] + " JAXA 契約金額 契約実績 調達結果 " + str(x["price"]))
    for p in jnext:
        add("打ち上げ", p["name"], "launches/" + p["slug"] + "/", p["when"],
            " ".join([p["name_short"], p["site_detail"], p["provider"], p["when"], p["date"],
                      p.get("viewing", {}).get("summary", ""), "打ち上げ予定 打上げ 日程 中継 見学",
                      *(x["name"] for x in p["payload"])]))
    for s in sites.values():
        add("見学", s["h1"], "kengaku/" + s["slug"] + "/", s["town"], " ".join(
            [s["rockets"], s["lead"], s.get("keywords", ""), "駐車場 見学 ツアー 予約 日程", *(x["name"] for x in s["spots"]),
             *(x.get("old") or "" for x in s["spots"]), *(p["when"] + p["name"] for p in jnext if p["site"] == s["slug"])]))
    for x in launches:
        if x.get("page") or not x.get("id"):
            continue
        add("打ち上げ", x["rocket_name"] + "｜" + x["mission_ja"], "launches/#launch-" + x["id"],
            x["when"], " ".join(filter(None, [x.get("site_ja"), x.get("provider_ja"), x.get("provider"), x.get("region"), x.get("name")])))
    (config.DIST_DIR / "static" / "search.json").write_text(
        json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
