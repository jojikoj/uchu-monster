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
REGIONS = {
    prefecture: name
    for name, area in (
        ("北海道", PREFS[:1]), ("東北", PREFS[1:7]), ("関東", PREFS[7:14]), ("中部", PREFS[14:23]),
        ("近畿 関西", PREFS[23:30]), ("中国地方", PREFS[30:35]), ("四国", PREFS[35:39]),
        ("九州", PREFS[39:46]), ("沖縄", PREFS[46:])
    ) for prefecture in area
}


def region(names):
    return " ".join(sorted({REGIONS[p] for p in names if p in REGIONS}))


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
                                     maker["office"]["area"] if maker["office"] else "", "宇宙 部品" if entry["group"] in {"motion","wheel","drive","power","radio","electronic","optics","body"} else "宇宙"]))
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


def search_data(companies, guides, proc, jnext, sites, launches, products, contracts, selections, testing, business, *, hub=None, plans=()) -> None:
    """静的な公開情報だけを格納。検索語や比較対象をサーバーに送らない。"""
    rows = []

    def add(group, name, path, detail, words="", end="", *, name_en=""):
        record = [group, name, "/" + path, detail, words, end]
        if name_en:
            record.append(name_en)
        rows.append(record)

    if hub:
        if "timeline" in hub:
            from . import timeline
            timeline.index(hub["timeline"], add)
        if "projects" in hub:
            from . import projects
            projects.index(hub["projects"], add)
        if "cabinet" in hub:
            from . import cabinet
            cabinet.index(hub["cabinet"], add)
        if "fleet" in hub:
            from . import fleet
            fleet.index(hub["fleet"], add)
        if "sbir" in hub:
            from . import sbir
            sbir.index(hub["sbir"], add)
        if "deals" in hub:
            from . import deals
            deals.index(hub["deals"],add)
        if "answers" in hub:
            from . import answers
            answers.index(hub["answers"],add)
        add("業界地図", hub["title"], hub["path"], "9分野の仕事・取引先・製品・契約例",
            "宇宙産業とは 宇宙企業 ビジネス 宇宙ビジネス 業界マップ 業界地図 企業一覧 全体像 サプライチェーン 商流 新規参入 事業参入")
        add("業界地図", "宇宙産業の市場規模", hub["path"] + "#market", "国内の売上高と世界の商業衛星産業・CSV",
            "売上高 推移 世界 日本 成長率 宇宙経済 宇宙市場 衛星産業 統計 データ 兆円 産業規模 市場動向")
        add("統計・資料", "宇宙産業の統計とCSV", hub["path"] + "#downloads", "市場・予算・企業・技術開発・契約の資料",
            "宇宙 産業データ 統計データ ダウンロード 表 一覧 集計 市場規模 推移 調査 資料 出典 予算 データセット")
        add("業界地図", "宇宙基本計画の工程表と政府の市場目標", hub["path"] + "#policy", "2026年12月25日決定の工程表と、2030年代早期に8兆円を目指す政策。",
            "宇宙産業 市場目標 市場規模 拡大 成長 倍増 宇宙政策 官公庁 政府 宇宙基本計画 工程表 最新 改訂 令和8年度 決定 閣議決定 2033年度 2030年 2040年 予測 13.6兆円 宇宙経済 事業 計画")
        for s in hub["sectors"]:
            add("業界地図", s["name"], hub["path"] + "#" + s["id"], s["label"] + " ・ 事業の仕組みと契約例",
                "宇宙産業 " + s["keywords"] + " " + " ".join(c["name"] for c in s["players"]))
        if "regions" in hub:
            region_page = hub["regions"]
            add("地域別", region_page["title"], region_page["path"], "掲載企業・試験設備・受注先・自治体の例を比較",
                "宇宙産業 地図 47都道府県 全国 都道府県別 宇宙企業 地域別 所在地 支援 S-NET 産業集積")
            add("地域別", "全国の宇宙産業の支援や開発事例", region_page["path"]+"#projects",
                "相談先・採択・実証・ものづくりを地域別に探す","地元 宇宙 産業振興 参入支援 相談窓口 地域 自治体 地場企業")
            for r in region_page["rows"]:
                evidence = []
                for n,unit in [(r["counts"]["firms"],"社"),(r["counts"]["orders"],"行の契約"),(r["counts"]["labs"],"件の試験")]:
                    if n:
                        evidence.append(f"{n:,}"+unit)
                add("地域別", r["title"], region_page["path"]+"#"+r["id"],
                    " ・ ".join(evidence+([r["story"]["title"]] if r["story"] else [])) or r.get("municipality",r["name"])+"の取組",
                    "宇宙企業 宇宙産業 宇宙ビジネス 地域 支援 JAXA 契約先 受注 " + r["search"])
        if "terms" in hub:
            glossary = hub["terms"]
            add("用語", glossary["title"], glossary["path"], "略語と商談での質問、契約・機器の例",
                "宇宙用語 宇宙ビジネス 宇宙産業 初心者 宇宙の用語集 宇宙開発 用語集 基礎知識 辞書 衛星 略語集")
            for group in glossary["groups"].values():
                add("用語",group["question"],glossary["path"]+"#compare-"+group["id"],
                    group["answer"]," ".join(group["words"])+" 違い 比較")
            for r in glossary["rows"]:
                add("用語",r["title"],glossary["path"]+"#"+r["id"],r["definition"],r["search"])
        if "startups" in hub:
            start = hub["startups"]
            add("スタートアップ", start["title"], start["path"], "J-Startup掲載の航空・宇宙分野と異業種から探す",
                "宇宙ベンチャー 一覧 日本 国内 宇宙スタートアップ 企業一覧 宇宙ビジネス 宇宙企業 比較 宇宙産業 J-Startup ベンチャー企業 新興企業")
            add("企業", "J-Startupの航空・宇宙分野の企業一覧", "kigyo/#j-startup",
                f"企業データベースの{start['in_directory']}社から選ぶ", "宇宙ベンチャー 一覧 宇宙スタートアップ 企業一覧")
            add("スタートアップ", "ABEJAの音声認識が軌道上で動くまで", start["path"]+"#voice",
                "「きぼう」船内ロボットと440万円の契約","JAXA 宇宙 ISS AI 参入事例 Int-Ball2 きぼう 音声認識")
            add("スタートアップ", "月の測位に使うLANS受信機、開発と概念設計の違い", start["path"]+"#lans",
                "アークエッジ・スペースの契約2件と基金の採択", "JAXA 宇宙戦略基金 企画競争 受注 一般競争入札 月測位 月面 探査車 ローバー LNSS LunaNet 月探査")
            for v in start["rows"]:
                add("スタートアップ",v["name"],start["path"]+"#"+v["id"],v["role"],v["search"])
        if "jobs" in hub:
            from . import occupations
            occupations.index(hub["jobs"],add)
        if "financing" in hub:
            from . import financing
            financing.index(hub["financing"],add)
        if "sales" in hub:
            sales = hub["sales"]
            add("決算",sales["title"],sales["path"],"宇宙企業の通期決算と補助金収入",
                "宇宙産業 宇宙ビジネス 宇宙企業 上場企業 売上高 決算書 データ 利用 事業収益 業績")
            add("決算","上場企業の営業損益と受注残",sales["path"]+"#backlog","各社の決算期と通期後の内訳",
                "宇宙企業 上場宇宙企業 上場 宇宙ベンチャー 宇宙スタートアップ 受注残高 営業利益 営業赤字 決算 比較 業績 補助金 IR 適時開示")
            for r in sales["rows"]:
                add("決算", r["title"]+"の"+r["label"], sales["path"]+"#"+r["id"],
                    r["term"]+" ・ "+r["scope"]+" ・ "+r["value_oku"]+"億円",
                    "決算 売上高 宇宙ビジネス 受注残高 営業利益 営業損益 補助金 "+("営業赤字 営業損失 " if r["operating"]<0 else "")+" ".join([r["name"],r["firm_name"],r["topic"],r["detail"],r.get("sub_label","")]))
        if "updates" in hub:
            updates = hub["updates"]
            add("発表", updates["title"], updates["path"], "企業発表・政策とその後の進み具合",
                "ニュース 宇宙産業 宇宙ニュース 産業ニュース 宇宙開発 宇宙政策 最新ニュース 時事 動向 プレスリリース")
            add("発表","海外の宇宙産業のニュース",updates["path"]+"#overseas","企業・機関の発表から探す",
                "世界 国際 海外の動き 宇宙ビジネス 海外 ニュース 契約 打ち上げ 政策 記事")
            for m in updates["months"]:
                add("発表",m["label"]+"の宇宙ビジネスの提携・契約発表",updates["path"]+"#alliances-"+m["key"],
                    f"日本企業と相手先の発表 {m['count']}件 ・ 合意、契約、続報を区別",
                    m["label"]+" "+m["key"]+" 宇宙産業 企業間 提携 発表 月別 ニュース 業務提携 協業 事業連携 共同研究 基本合意 出資 契約 一覧")
            for row in updates["rows"]:
                add("発表", row["title"], updates["path"]+"#"+row["id"],
                    " ・ ".join([row["date"], row["tag"], row["org"]]), row["search"])
        if "agenda" in hub:
            dates = hub["agenda"]
            add("日程", dates["title"], dates["path"], "入札・商談会・展示会・セミナーの予定",
                "宇宙 イベント 宇宙関連イベント 展示会 セミナー 公募 締切 手続き 開催カレンダー 予定")
            for row in dates["active"]:
                if row["category"] in ("event","call"):
                    add("日程", row["title"], dates["path"]+"#"+row["id"],
                        " ・ ".join([row["date_label"],row["label"],row["area"]]),
                        row["search"] + (" 宇宙 イベント " if row["category"] == "event" else " 宇宙 公募 ") + row["event_label"], row["expires"])
            for ref, name, detail, url, tags in dates["standing"]:
                add("公式窓口", name, dates["path"] + "#" + ref, detail, tags)
        if "history" in hub:
            history = hub["history"]
            add("契約実績", history["title"], history["path"], "契約先・仕事内容・金額を検索 ／ 5年分",
                "JAXA 受注 落札価格 落札結果 契約金額 過去の入札 入札結果 契約先一覧 競争入札 取引 契約実績 調達 調達先 物品 役務 受注企業 中央値")
            for r in history["rows"]:
                if r.get("example"):
                    continue
                add("過去の契約", r["title"], history["path"]+"#"+r["id"],
                    " ・ ".join(filter(None, [r["date"], r["party"], f'{r["price"]:,}円'])),
                    "JAXA 受注契約 " + r["method"]+" "+str(r["price"])+" "+r.get("same","")+" No."+str(r["no"]))
            forecast = hub["forecast"]
            add("公告予定", forecast["title"], forecast["path"], "2027年1〜3月分 ・ 正式な公告の前の資料",
                "JAXA 契約 予定 発注 見通し 予告 調達 第四半期 入札予定 予定表 発注見通し")
            for r in forecast["rows"]:
                add("公告予定", r["title"], forecast["path"]+"#"+r["id"], r["when"]+"予定 ・ "+r["method"],
                    "JAXA 公告予定 " + r["search"])
        if "routes" in hub:
            route = hub["routes"]
            add("提案の実績", route["title"], route["path"], "随意契約表から選定理由を調べる ・ 5年比較",
                "JAXA 企画競争 企画提案 技術提案方式 RFP 随意契約 プロポーザル 契約先 金額 過去の契約")
            add("提案の実績", "打ち上げの中継番組を作る仕事", route["path"]+"#video", "金額と記録撮影の有無 ・ 2件を比較",
                "JAXA 放送 番組制作 広報 映像 イプシロン 7号機 HTV-X 中継費 打上げ ライブ配信")
            for r in route["rows"]:
                add("提案の実績", r["title"], route["path"]+"#"+r["id"],
                    f'{r["label"]} ・ {r["name"]} ・ {r["price"]:,}円',
                    "JAXA 受注 契約 随意契約 " + r["search"])
        if "vendors" in hub:
            vendors = hub["vendors"]
            add("契約先", vendors["title"], vendors["path"], f'{vendors["count"]:,}名義 ・ 仕事内容と契約年度で比較',
                "JAXAとの取引 契約先一覧 契約企業 受注企業一覧 取引先 取引企業 受注実績 契約実績 仕入先 業者 落札企業 受注先 年度別")
            for v in vendors["rows"]:
                if v["count"]>1:
                    add("契約先", v["title"], vendors["path"]+"#"+v["id"], "JAXAの契約 "+str(v["count"])+"行 ・ 年度別",
                        "契約先 受注企業 " + " ".join(v["alternate"]+[v["tags"]]))
        if "fund" in hub:
            f = hub["fund"]
            add("採択課題", f["title"], f["path"], f'{len(f["rows"])}件 ・ 企業／大学／技術で検索',
                "JAXA 研究開発 助成 採択企業 採択事業 採択先 採択一覧 公募 宇宙戦略基金 第一期 第二期 第三期 テーマ 代表機関")
            add("公募", "宇宙戦略基金で公募中のテーマ", f["path"]+"#applications",
                f'{f["applications"]["checked"]}確認 ・ 受付中の技術開発テーマは{f["applications"]["count"]}件',
                "JAXA 募集 いま いつから 現在 応募 受付状況 公募中のテーマ 技術開発 最新 締切")
            add("採択課題", "宇宙戦略基金の採択課題と実施予定期間", f["path"]+"#periods",
                f'実施予定{f["schedule"]["count"]}件 ・ 終了予定年とPRシート集',
                "宇宙戦略基金 JAXA 採択期間 開始時期 いつまで 研究期間 終了年度 開発 スケジュール PRシート")
            for year,n in f["schedule"]["years"]:
                add("採択課題", "宇宙戦略基金で"+year+"年に終了予定の採択課題",f["path"]+"#end-"+year,
                    f"{n}件 ・ 実施機関がPRシートで示した予定", "実施期間 開発終了 JAXA 終了時期")
            add("採択課題", "宇宙戦略基金の結果公表を待つテーマ", f["path"]+"#pending", "締切済み ・ 結果の公表予定",
                "JAXA 採択予定 再公募 追加公募 " + " ".join(t["name"] for t in f["pending"]))
            add("採択課題", "宇宙戦略基金の代表機関別・公募テーマ別の集計", f["path"]+"#distribution",
                "採択を期別・分野別に集計 ／ CSV", "企業別 大学 採択件数 採択機関 データ 課題一覧 JAXA")
            for v in f.get("repeated", []):
                add("採択課題", v["name"]+"の採択課題", f["path"]+"#"+v["target"],
                    "宇宙戦略基金 ・ 代表機関として"+str(v["count"])+"件","JAXA 研究開発 採択実績 企業別 代表機関")
            for r in f["rows"]:
                add("採択課題", r["title"], f["path"]+"#"+r["id"], " ・ ".join([r["org"], r["field"], r["period"], r["date"]]), r["search"])
        if "budget" in hub:
            money = hub["budget"]
            add("国の予算", money["title"], money["path"], "2027年度の政府案・要求と当初案5年分", money["keywords"])
            add("国の予算", "宇宙予算の府省別内訳", money["path"]+"#ministries", "13府省の比較とCSV",
                "宇宙関係予算 省庁別 2027年度 令和9年度 予算 概算要求 事項要求 " + " ".join(x["name"] for x in money["summary"]["agencies"]))
            add("国の予算", "日本の宇宙予算の推移", money["path"]+"#history", "2022〜2026年度の当初案・補正・基金",
                "宇宙関係予算 5年 宇宙開発費 推移 予算 宇宙予算 2022 2023 2024 2025 2026")
            for row in money["rows"]:
                add("国の予算", row["title"], money["path"]+"#"+row["id"],
                    row["org"]+" ・ 2027年度"+row["stage"]+" "+row["value"]+"億円",row["search"])
        if "earth" in hub:
            earth = hub["earth"]
            add("観測データ", earth["title"]+"と無料で見られる衛星画像", earth["path"], "目的から選ぶ公開地図と入手方法", earth["keywords"]+" 地球観測データ")
            add("観測データ", "衛星画像の解像度から区画の画素数を計算する", earth["path"]+"#size",
                "横と縦の長さから格子の細かさを比較", "衛星画像 衛星データ 解像度 分解能 何メートル 画素 計算 ピクセル")
            for row in earth["rows"]:
                add("観測データ", row["title"], earth["path"]+"#"+row["id"], row["purpose"]+" ・ "+row["access"], row["search"])
        if "cases" in hub:
            cases = hub["cases"]
            add("活用事例", cases["title"], cases["path"], "衛星データ・通信・測位と宇宙実験", cases["keywords"]+" 自治体 農業 漁業 林業 保険 建設")
            add("活用事例", "漏水調査の5市比較", cases["path"]+"#compare", "調査距離・発見率・現地調査の日数を試算",
                "水道 水道管 管路 漏水調査 衛星データ 自治体 活用事例 検出率 人日 試算 現場")
            for case in cases["rows"]:
                add("活用事例", case["title"], cases["path"]+"#"+case["id"],
                    case["user"] + " ・ " + case["mode"], case["search"] + " 活用事例")
    add("企業", "宇宙企業の一覧と比較", "kigyo/", f"{len(companies)}社 ・ 事業・製品・地域・公開資料",
        "宇宙企業一覧 国内 日本 人工衛星 宇宙産業 宇宙関連企業 宇宙ビジネス 企業データベース 会社 メーカー サプライヤー 所在地 取引先")
    category_words = {
        "launch": "ロケットメーカー ロケット企業 ロケット会社 打ち上げ事業者 宇宙輸送",
        "satellite": "人工衛星メーカー 衛星メーカー 衛星製造会社 衛星開発 衛星バス 小型衛星",
        "component": "部品メーカー 加工会社 素材メーカー 宇宙部品 製造業",
        "ground": "地上局 地上設備メーカー 地上システム アンテナ 衛星通信会社",
        "service": "人工衛星データ 観測データ 衛星画像 解析会社",
        "exploration": "月面探査 月探査 月輸送 デブリ除去 軌道上サービス",
    }
    for cat in read("kigyo_categories")["categories"]:
        slug = cat["id"]
        if slug == "test":  # 試験企業と利用できる設備は下でまとめる
            continue
        size = sum(slug in c["categories"] for c in companies)
        add("企業一覧", cat["name"] + "の企業", "kigyo/"+slug+"/", f"{size}社 ・ 事業・製品・窓口を比較",
            "日本 国内 会社 企業一覧 " + category_words[slug])
    add("製品・加工","衛星の製品・加工事例","products/","仕様・メーカー・見積依頼先を比較",
        "人工衛星 部品 宇宙部品 製品一覧 価格調査 加工会社 宇宙製造業")
    add("試験設備","衛星の試験設備と利用料金","kigyo/test/","熱真空試験・振動試験を比較",
        "試験会社 企業一覧 試験所 依頼先 試験機関 機器 地域 費用 価格")
    add("ガイド","宇宙産業への参入ガイド","guide/","仕事の流れと参入前に調べること",
        "宇宙ビジネス 中小企業 新規参入 初めて ものづくり 参入方法")
    add("公募","入札・公募の一覧","nyusatsu/","受付中の案件と手続きの期限",
        "JAXA 官公需 競争入札 調達 募集中 締切 入札情報 公告 入札公告 調達公告 調達情報 公募情報 入札一覧")
    for g in guides:
        add("ガイド", g["short"], f"guide/{g['slug']}/", g["kind"], g["h1"] + " " + g["search_text"])
    for r in proc["open"] + proc["check"]:
        due = ((r.get("next_date") or "") + " " + (r.get("next_time") or "") + " " +
                   (r["next_label"] if r.get("next_date") else "期限は公告を確認")).strip()
        add("公募", r["name"], "nyusatsu/#bid-" + r["id"], due + " ・ " + r["org"],
            " ".join(filter(None, [r["category"], r.get("contract_no"), r.get("method"), r.get("qualification"),
                                   r.get("due_label"), "入札 締切 公募", r.get("eligibility"), r.get("official")])), r["search_end"])
    for r in proc["notice"]:
        add("公示", r["name"], "nyusatsu/#bid-" + r["id"], "随意契約の公示・応募対象外 ・ " + r["org"],
            " ".join([r["category"], "随意契約 JAXA 公示"]))
    for c in companies:
        hint = c["office"]["area"] + " ・ " if c["office"] else ""
        detail = "、".join(c["products"][:2])
        add("企業", c["name"], "kigyo/#" + c["id"], hint + detail,
            "宇宙企業 " + region(c["prefectures"]) + " " + c["keywords"] + " " + c.get("background",""),
            name_en=c.get("name_en"))
    needs, events = business["needs"], business["matching"]
    add("ニーズ", needs["h1"], needs["path"], "北海道・長野の公開資料から、技術と条件で探す",
        "宇宙産業 商談会 ものづくり 共同開発 取引先 調達 加工 参入 技術提案")
    add("ニーズ", "宇宙関連の仕事に実績や認証は必要か", needs["path"]+"#requirements",
        "公開ニーズの16工程と6条件を見比べる", "宇宙 参入 実績不問 認証不要 JIS Q 9100 未経験 町工場 部品加工 試作 受注 商談 検査")
    for x in needs["rows"]:
        add("ニーズ", x["title"], needs["path"] + "#need-" + x["id"],
            " ・ ".join([x["label"], x["buyer"], x["field"], x["entry"]["upcoming"] + " " + x["entry"]["when"]]),
            "公開ニーズ " + x["search"], x["entry"]["stop"].isoformat())
    add("商談会", events["h1"], events["path"], "2027年1〜2月 ・ 参加条件と日程", events["description"])
    for e in events["events"]:
        add("商談会", e["title"], events["path"] + "#" + e["id"],
            e["city"] + " ・ " + e["first"]["when"] + " 期限", e["search"], e["first"]["stop"].isoformat())
    for lab in testing.values():
        add("試験設備", lab["short"], lab["path"], f'{lab["count"]}件 ・ 料金・仕様・受付状況', lab["aliases"]+" 価格 試験機関 依頼先")
        for x in lab["rows"]:
            add("試験設備", x["model"] + "｜" + x["org"], lab["path"] + "#lab-" + x["id"],
                lab["subject"] + " ・ " + x["area"] + " ・ " + " / ".join(x["types"]), x["search"]+" 試験設備 衛星 "+region([x["pref"]]))
    for f in selections.values():
        add("選定表", f["short"], f["path"], f["focus"], "選定 比較 仕様 見積り " + f["search"])
    for p in products:
        add("製品・加工", p["name"], "products/#p-" + p["id"],
            " ・ ".join((p["brand"], p["kind"], p["use"])), p["keywords"])
    add("契約実績", "JAXAの契約実績と金額", "nyusatsu/results/", "2026年4〜10月 ・ 物品と役務",
        "落札 結果 契約実績 契約金額 調達 受注 企業 調べる 価格")
    add("契約実績", "JAXAの契約金額を5年比較", "nyusatsu/statistics/", "月別の中央値・金額帯・CSV",
        "2022 2023 2024 2025 2026 宇宙 入札 調達 統計 推移 過去 受注件数 価格 役務 データ")
    if hub and "history" in hub:
        add("契約実績", "仕事別に見るJAXAの契約金額と時期", "nyusatsu/statistics/#work",
            "18区分の年別比較とCSV ・ 4月1日付と1,000万円未満の割合",
            "受注 業種別 仕事内容 中央値 統計 入札 推移 時期 " + " ".join(hub["history"]["categories"]))
    for x in contracts["examples"]:
        alt = hub["history"]["by_id"]["2026-"+str(x["id"])]["title"] if hub and "history" in hub else ""
        add("契約実績", x["work"], "nyusatsu/results/#record-" + str(x["id"]),
            " ・ ".join([x["date"], x["party"], x["amount"]]), x["label"] + " JAXA 契約金額 契約実績 調達結果 受注 " + str(x["price"]) + " " + alt)
    add("見学", "日本のロケット打ち上げを見学する", "kengaku/",
        "3射場の場所・見学条件・交通費を比較", "国内 日本の射場 発射場 ロケット打ち上げ場所 どこ 見学場所 ツアー 交通 料金")
    add("打ち上げ", "ロケット打ち上げ予定", "launches/", "世界の予定・中継と最近の打ち上げ結果", "日付 日本時間 打ち上げスケジュール 日程 今日の打ち上げ 今週の打ち上げ 発射 時刻 時間 情報 予定時間 速報")
    add("打ち上げ", "今日の打ち上げ", "launches/#today", "本日の予定と結果", "今日 ロケット 打ち上げ予定 日本時間")
    add("打ち上げ", "今後7日間の打ち上げ", "launches/#week", "今日から7日間の予定", "今週の打ち上げ ロケット 打ち上げ予定 一週間")
    add("打ち上げ", "日本のロケット打ち上げ予定", "launches/japan/", "日本の射場別・機体別の予定と実績", "H3 予定 予定日 日付 日程 種子島 内之浦 串本 JAXA 国内射場 発射場")
    if hub and "japan_results" in hub:
        from . import japan_results
        japan_results.index(hub["japan_results"],add)
    for u in plans:
        if u.get("anchor"):
            add("打ち上げ", u["name"], "launches/japan/#" + u["anchor"], "日付の発表前・公式の見通し",
                "日本 ロケット 打ち上げ予定 打上げ時期 いつ 日程 未定 " + u["official"])
    next_rockets = set()
    for p in jnext:
        rocket = p["slug"].split("-")[0]
        upcoming = "次回打ち上げ 次の打ち上げ 次回の打ち上げ" if rocket not in next_rockets else ""
        next_rockets.add(rocket)
        add("打ち上げ", p["name"], "launches/" + p["slug"] + "/", p["when"],
            " ".join([p["name_short"], p["name_short"].replace(" ", ""), upcoming, p["slug"].replace("-", " "), p["slug"], p["site_detail"], p["provider"], p["when"], p["date"],
                      p.get("viewing", {}).get("summary", ""), "ロケット打ち上げ予定 打上げ 予定日 日程 いつ 中継 ライブ配信 見学 見学場",
                      *(x["name"] for x in p["payload"])]))
    for s in sites.values():
        add("見学", s["h1"], "kengaku/" + s["slug"] + "/", s["town"], " ".join(
            [s["rockets"], s["lead"], s.get("keywords", ""), "ロケット打ち上げ 駐車場 見学場所 ロケット発射場 見える場所 見学場 ツアー 予約 日程", *(x["name"] for x in s["spots"]),
             *(x.get("old") or "" for x in s["spots"]), *(p["when"] + p["name"] for p in jnext if p["site"] == s["slug"])]))
    for x in launches:
        if x.get("page") or not x.get("id"):
            continue
        add("打ち上げ", x["rocket_name"] + "｜" + x["mission_ja"], "launches/#launch-" + x["id"],
            x["when"], " ".join(filter(None, ["ロケット 打ち上げ予定 打上げ日程 いつ", x.get("site_ja"), x.get("provider_ja"), x.get("provider"), x.get("region"), x.get("name")])))
    (config.DIST_DIR / "static" / "search.json").write_text(
        json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
