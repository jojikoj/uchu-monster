"""J-Startupの全国版とJAXAの二つの資料を、企業の公表名義で突き合わせる。"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import date
from urllib.parse import urlsplit
import unicodedata

from . import config, industry, research, statistics_index


PATH = "industry/startups/"
FILE = PATH + "company-evidence.csv"


def normalize(s):
    # 法人格の位置、中点や長音の有無は推測で直さない。
    return "".join(unicodedata.normalize("NFKC",s).casefold().split())


def prepare(hub, firms, sectors, articles):
    data = industry.read("startup_work")
    grants, deals = defaultdict(list), defaultdict(list)
    for item in hub["fund"]["rows"]:
        grants[normalize(item["org"])].append(item)
    for item in hub["history"]["rows"]:
        if item["party"]:
            deals[normalize(item["party"])].append(item)
    rows, used = [], set()
    source = data["rows"]
    directory = industry.read("company_registry")["numbers"]
    research.attach_registry({r["id"]:r for r in source}, dict(checked=data["checked"], numbers={
        r["id"]:directory[r["firm"]] if r.get("firm") else r["corporate"] for r in source
    }))
    for r in source:
        name = normalize(r["name"])
        if (not name or name in used or not r["profile"].startswith(data["index"]) or not r["role"] or not r["question"]):
            raise ValueError("J-Startupの名義と出典 " + r["id"])
        used.add(name)
        r["pref"] = next((p for p in industry.PREFS if r["area"].startswith(p)), None)
        link = r.get("website") or r.get("announcement", "")
        if (not r["pref"] or r["area"] == r["pref"] or urlsplit(link).scheme != "https"
                or not urlsplit(link).hostname or bool(r.get("website")) == bool(r.get("announcement"))):
            raise ValueError("登記上の本店と会社の情報 " + name)
        if r.get("announcement"):
            if date.fromisoformat(r["announced"]) > date.fromisoformat(data["checked"]):
                raise ValueError("発表日の確認 " + name)
            r["site_label"] = "自社発表（" + r["announced"].replace("-", "/") + "）"
        else:
            r["site_label"] = "グループ公式サイト" if r.get("group") else "会社公式サイト"
        r["site"] = link
        r.update(title=r["name"], url=r["profile"], space=r["field"]=="航空/宇宙", section=sectors[r["sector"]]["name"])
        r["grants"] = [dict(id=x["id"], title=x["title"], date=x["date"], source=x["url"]) for x in grants[name]]
        r["contracts"] = [dict(id=x["id"], title=x["title"], price=x["price"], date=x["date"], source=x["url"]) for x in deals[name]]
        if not r["space"] and not (r["grants"] or r["contracts"]):
            raise ValueError("航空・宇宙の分類外の収録理由 " + name)
        if r["contracts"]:
            number=r.get("number","")
            if len({x["vendor_id"] for x in deals[name]})!=1 or r["registry"]["number"] != number:
                raise ValueError("同名の契約先を確認 " + name)
            for x in deals[name]:
                x["startup"] = r["id"]
        for x in grants[name]:
            x["startup"] = r["id"]
        firm = firms[r["firm"]] if r.get("firm") else None
        if firm:
            if (normalize(firm["name"]) != name.replace("株式会社","")
                    or any(x.get("company")!=r["firm"] for x in grants[name]+deals[name])):
                raise ValueError("会社名と掲載資料の名義 " + name)
            firm["startup"] = r["id"]
            r["buyer"] = bool(firm.get("needs"))
        r["search"] = " ".join([r["name"],r["section"],r["role"],r["field"],r["question"],r["area"],r["registry"]["number"],
                                *(x["title"] for x in r["grants"]+r["contracts"]),
                                firm.get("name_en") or "" if firm else "", "J-Startup スタートアップ",
                                "公開ニーズ" if r.get("buyer") else "", "宇宙戦略基金 採択" if r["grants"] else "",
                                "JAXA 契約" if r["contracts"] else ""])
        rows.append(r)
    research.validate(rows,data["checked"])
    total = data["total"]
    core = sum(r["space"] for r in rows)
    with_grants = sum(bool(r["grants"]) for r in rows)
    with_deals = sum(bool(r["contracts"]) for r in rows)
    overlap = sum(bool(r["contracts"] and r["grants"]) for r in rows)
    if core>total or len({r["profile"] for r in rows})!=len(rows):
        raise ValueError("掲載会社の内訳")
    story = next(r for r in rows if r["id"]=="startup-abeja")
    if len(story["contracts"])!=1 or (story["contracts"][0]["id"],story["contracts"][0]["price"])!=("contract-2025-1050",4400000):
        raise ValueError("音声認識の契約と記事の突合")
    desc=(f"国のJ-Startupの航空・宇宙分類{core}社と、別分野で宇宙戦略基金やJAXAの契約に同名のある{len(rows)-core}社。"
          "本店所在地、事業の内容、採択課題、契約日・金額と原資料を調べられます。船内での音声認識と月の測位に関わる仕事も紹介。")
    ld = statistics_index.schema("J-Startupと宇宙戦略基金・JAXAの契約の照合",desc,PATH+"#method",
            [("公表名義と照合資料",FILE)],[data["index"],"https://fund.jaxa.jp/jigyou/","https://stage.tksc.jaxa.jp/compe/zui/index_zui.html"],
            ["掲載名義","法人番号","本店所在地（市区町村）","公式の分類","採択課題の件数","競争入札の契約行数"])
    return dict(key="startups",path=PATH,title="宇宙スタートアップと異業種の仕事",rows=rows,
                meta="宇宙スタートアップ一覧｜J-Startupの企業と基金・JAXA契約を照合｜UCHU", description=desc,
                checked=data["checked"], source=data, image=articles["jem-sfcb-review"]["img"],
                by_pref={p:sum(r["pref"]==p for r in rows) for p in industry.PREFS if any(r["pref"]==p for r in rows)},
                sites=sum(bool(r.get("website")) for r in rows),
                by_field=Counter(x["section"] for x in rows), core=core, outside=len(rows)-core, overlap=overlap,
                in_directory=sum(bool(r.get("firm")) for r in rows),
                grants=with_grants, contracts=with_deals, story=story["contracts"][0], file=FILE, datasets=[ld])


def lunar_example(hub):
    """同日に発表された二つの仕事。表の違う企画競争を一般競争の集計に混ぜない。"""
    firm = next(r for r in hub["startups"]["rows"] if r["id"] == "startup-arkedge")
    grant = next(r for r in hub["fund"]["rows"] if r["id"] == "fund-16")
    receiver = hub["history"]["by_id"]["2026-807"]
    rover = hub["routes"]["index"][1878]
    if (grant["org"] != firm["name"] or receiver["party"] != firm["name"]
            or rover["name"] != firm["name"] or rover["number"] != firm["number"]
            or grant["date"] != "2024-11-22" or "月" not in grant["title"]
            or any("LANS" not in r["title"] for r in (receiver, rover))
            or (receiver["date"], receiver["method"], receiver["price"]) != ("2026-09-04", "価格評価", 386540000)
            or (rover["date"], rover["method"], rover["price"]) != ("2026-10-26", "plan", 9999000)):
        raise ValueError("月測位の実証衛星・受信機・ローバー用の概念設計を再照合")
    return dict(grant=grant, receiver=receiver, rover=rover)


def write(page):
    out=config.DIST_DIR/FILE
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["J-Startupの名義","全国版の分類","関連分野（UCHU）","仕事の概要","J-Startup企業紹介",
                    "基金の同名の代表機関（課題数）","同名のJAXA競争入札（行数）","基金の出典","契約の出典",
                    "照合範囲","確認日","資料別の内訳（UCHU）",
                    "法人番号","登記上の本店（市区町村）","Gビズインフォ","会社資料の区分","会社資料"])
        for r in page["rows"]:
            w.writerow([r["name"],r["field"],r["section"],r["role"],r["url"],len(r["grants"]),len(r["contracts"]),
                " ".join(v["source"] for v in r["grants"]), " ".join(v["source"] for v in r["contracts"]),
                "0は対象資料内で同名なし。基金は代表機関。契約は物品・役務の競争入札、2022年度〜2026年10月30日。",
                page["checked"],config.SITE_BASE_URL+"/"+PATH+"#"+r["id"],
                r["registry"]["number"],r["area"],r["registry"]["url"],r["site_label"],r["site"]])
