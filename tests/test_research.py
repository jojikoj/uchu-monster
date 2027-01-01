"""産業、予告、実績を区別し、記事の根拠とページ間の参照を再現する。"""
import csv
from collections import Counter
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gen import agenda, answers, awards, bids, budget, build, config, deals, earth, financing, fiscal, fund_periods, industry, japan_results, labs, market, occupations, opportunities, qualified, regions, research, routes, sales, startups, statistics_index, terms, timeline, trade, vendors, work_stats


def fixtures():
    directory = industry.directory()
    companies = directory["companies"]
    now = datetime(2027, 1, 1, 9, tzinfo=config.JST)
    op = opportunities.prepare(now)
    opportunities.attach_companies(op, companies)
    sectors = market.sections(directory, industry.catalog(companies), op["needs"])
    articles = {k: {"img": v} for k, v in industry.read("guide_images")["guides"].items()}
    return {c["id"]: c for c in companies}, {x["id"]: x for x in sectors}, articles


class ContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firms, _, cls.guides = fixtures()
        cls.work = trade.history(cls.firms, awards.load(list(cls.firms.values())), cls.guides)
        cls.full = cls.work["rows"]
        cls.rows = [r for r in cls.full if r["window"]]
        cls.plan = trade.forecast(cls.work, cls.guides, date(2027, 1, 1))

    def test_proposal_routes(self):
        page = routes.prepare(self.firms, self.guides)
        p = page["latest"]
        self.assertEqual((p["raw"],p["change"],p["unit"],p["zero"],p["negative"],p["n"]),
                         (1944,636,186,163,0,959))
        self.assertEqual(p["plan"],dict(n=193,median=4188999,first=112,low=150))
        self.assertEqual(p["tech"],dict(n=10,median=333791700,first=8,low=0))
        self.assertEqual(p["other"]["n"],756)
        self.assertEqual(sum(y["raw"] for y in page["periods"]),10969)
        self.assertEqual([y["plan"]["n"] for y in page["periods"]],[216,171,186,163,193])
        self.assertEqual([y["tech"]["n"] for y in page["periods"]],[6,10,7,11,10])
        self.assertEqual([page["companies"][k] for k in ("n","median","low")],[39,10199998,16])
        self.assertEqual(len(page["index"]),203)
        self.assertEqual({v["category"] for v in page["rows"]},routes.TOPICS)
        self.assertTrue(all(v["keywords"].strip() for v in page["rows"]))
        for a,row in page["index"].items():
            for b in row.get("related", []):
                self.assertIn(a, page["index"][b]["related"])
        self.assertEqual(page["prior_count"],7)
        self.assertEqual(sum(len(r["previous"]) for r in page["rows"]),19)
        self.assertEqual(p["comparisons"]["plan"]["excluded"],[115,134,110,0])
        self.assertEqual(p["comparisons"]["other"]["under_two"],24)
        self.assertEqual(p["comparisons"]["plan"]["sep_median"],3770000)

        self.assertEqual([v["price"] for v in page["video"]],[8499700,11966900])
        self.assertEqual(page["index"][325]["related"],[1927])
        self.assertTrue(page["index"][1132]["company"])
        self.assertFalse(page["index"][103]["firm"])
        self.assertEqual(page["index"][1878]["firm"],"arkedge")
        self.assertEqual(sum(n for k,name,n in page["firms"]),12)
        self.assertEqual(len(page["firms"]),8)
        # 2つの公表表に同じ番号がある場合も、別の契約として扱う。
        self.assertEqual(page["index"][695]["id"],"proposal-695")
        self.assertNotEqual(page["index"][695]["price"],self.work["by_id"]["2026-695"]["price"])
        self.assertFalse({r["id"] for r in self.full} & {r["id"] for r in page["rows"]})
        with TemporaryDirectory() as folder, patch.object(config,"DIST_DIR",Path(folder)):
            (Path(folder)/routes.PATH).mkdir(parents=True)
            routes.write(page)
            lines = (Path(folder)/routes.FILE).read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(len(lines),16)
            self.assertTrue(all("jaxa.jp" in x and "/nyusatsu/routes/#method" in x for x in lines[1:]))

    def test_proposals_keep_separate_from_bids(self):
        doc = industry.read("contract_routes")
        doc["periods"][-1]["tech"]["n"]+=1
        with self.assertRaises(ValueError):
            routes.check_years(doc["periods"])
        changed = industry.read("contract_routes")
        changed["rows"][0]["no"]=changed["rows"][1]["no"]
        original = industry.read
        with patch.object(industry,"read",side_effect=lambda k: changed if k=="contract_routes" else original(k)):
            with self.assertRaises(ValueError):
                routes.prepare(self.firms,self.guides)

    def test_location_dimensions(self):
        firms, sectors, articles = fixtures()
        companies = list(firms.values())
        testing = labs.prepare(companies,[dict(slug=k) for k in articles])
        hub = dict(history=self.work,cases=research.cases(firms,sectors,articles),fund=research.fund(firms,sectors,articles))
        page = regions.prepare(companies,testing,hub)
        areas = {r["name"]:r for r in page["rows"]}
        self.assertEqual(list(areas),industry.PREFS)
        self.assertEqual(sum(len(group) for group in page["projects"].values()),47)
        self.assertTrue(all(page["projects"].values()))
        self.assertEqual(len({r["story"]["url"] for r in page["rows"]}),47)
        self.assertTrue(all(r["story"]["url"] in page["datasets"][0]["isBasedOn"] for r in page["rows"]))
        self.assertIn("早稲田大学",areas["佐賀県"]["story"]["fact"])
        self.assertIn("振動試験",areas["神奈川県"]["story"]["fact"])
        self.assertEqual(page["totals"],dict(orders=3598,firms=152,labs=87,case=15))
        self.assertEqual((page["selected"],page["parties"],page["multi"]),(13,998,4))
        self.assertEqual([n for label,n in page["excluded"]],[27,7,2,11])
        self.assertEqual(page["mode_counts"]["orders"],40)
        self.assertEqual(areas["長野県"]["municipality"],"長野市")
        self.assertEqual(page["mode_counts"]["case"],11)
        self.assertEqual(areas["愛知県"]["counts"]["case"],2)
        self.assertEqual(areas["静岡県"]["counts"]["case"],1)
        self.assertEqual(areas["愛知県"]["municipality"],"豊橋市")
        self.assertEqual(areas["佐賀県"]["all"]["n"],0)
        self.assertEqual(areas["佐賀県"]["themes"][0]["id"],"fund-63")
        self.assertEqual((areas["福岡県"]["all"]["n"],areas["福岡県"]["all"]["median"]),(37,8339760))
        self.assertEqual(areas["長崎県"]["all"]["median"],16727415.5)
        self.assertFalse(self.work["by_id"]["2024-2249"]["area"])
        self.assertTrue(all("窓口" not in x["area"] for area in areas.values() for x in area["labs"]))
        self.assertEqual(sum(area["recent"]["n"] for area in areas.values()),303)
        with TemporaryDirectory() as folder, patch.object(config,"DIST_DIR",Path(folder)):
            (Path(folder)/regions.PATH).mkdir(parents=True)
            regions.write(page)
            lines = (Path(folder)/regions.FILE).read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(len(lines),48)
            self.assertTrue(all("/industry/regions/#" in line for line in lines[1:]))

    def test_reject_duplicated_prefecture(self):
        by_pref = industry.read("contract_regions")
        by_pref["北海道"]["2025"].append(by_pref["東京都"]["2025"][0])
        with patch.object(industry,"read",return_value=by_pref):
            with self.assertRaises(ValueError):
                regions.addresses(deepcopy(self.work))

    def test_work_comparison(self):
        compare = work_stats.prepare(self.work)
        self.assertEqual([v["length"] for v in compare["spans"].values()], [72,90])
        self.assertEqual(len({x["id"] for x in compare["jumps"]}), len(compare["jumps"]))
        for key, span in compare["spans"].items():
            data = self.rows if key=="common" else [r for r in self.full if r["date"]<"2026-04-01"]
            for row in span["rows"]:
                actual = [r for r in data if r["kind"]==row["kind"]]
                self.assertEqual(row["n"],len(actual))
                self.assertEqual(row["mid"],median(x["price"] for x in actual))
                self.assertEqual(row["under"],sum(x["price"]<10000000 for x in actual))
                self.assertEqual(row["first"],sum(x["date"].endswith("-04-01") for x in actual))
                for y in row["annual"]:
                    group = [r for r in actual if r["year"]==y["year"]]
                    self.assertEqual(y["mid"],median(x["price"] for x in group) if group else None)
                    self.assertEqual(y["rate"] is None,not group)
        full = {r["kind"]:r for r in compare["spans"]["fiscal"]["rows"]}
        self.assertEqual((full["機器の開発・製作"]["n"],full["機器の開発・製作"]["first"]),(247,12))
        self.assertEqual((full["設備の保守・運転"]["n"],full["設備の保守・運転"]["first"]),(324,135))

    def test_contract_window(self):
        self.assertEqual(len(self.rows), 2395)
        self.assertEqual(len(self.work["by_id"]), len(self.full))
        self.assertEqual(sum(bool(r.get("example")) for r in self.rows), 65)
        self.assertEqual(sum(not r["party"] for r in self.rows), 21)
        self.assertEqual(median(r["price"] for r in self.rows), 8459000)
        self.assertEqual(sum(r["price"]<10**7 for r in self.rows), 1323)
        self.assertEqual(len(self.work["parties"]), 1008)
        self.assertEqual(len(self.full), 3645)
        self.assertEqual(self.work["stats"]["median"],7150000)
        self.assertEqual(self.work["stats"]["low"],2181)
        self.assertEqual(sum(not r["party"] for r in self.full),27)
        self.assertEqual([r["date"] for r in self.full],sorted((r["date"] for r in self.full),reverse=True))
        self.assertTrue(all("04-01" <= r["date"][5:] <= "10-30" for r in self.rows))
        self.assertTrue(all(not r.get("vendor_id") for r in self.rows if not r["party"]))

    def test_fiscal_calendar(self):
        report=self.work["fiscal"]
        self.assertEqual((report["count"],report["first"],report["later"]["n"]),(3339,873,1250))
        self.assertEqual(report["summaries"]["all"]["all"]["maker"],200)
        self.assertEqual(report["later"]["maker"],89)
        self.assertEqual([r["n"] for r in report["summaries"]["all"]["monthly"]],
                         [941,76,175,200,175,259,280,321,332,276,195,109])
        self.assertEqual(self.work["by_id"]["2022-1427"]["price"],1)
        self.assertEqual(self.work["by_id"]["2023-1290"]["date"],"2023-12-01")
        self.assertEqual(fiscal.year_of(date(2024,3,31)),"2023")
        self.assertEqual(fiscal.year_of(date(2024,4,1)),"2024")
        self.assertEqual(sum(r["date"].endswith("-10-31") for r in self.full),17)
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            import csv
            fiscal.write(report)
            with (Path(tmp)/report["file"]).open(encoding="utf-8-sig") as f:
                rows=list(csv.reader(f))
            self.assertEqual(len(rows),49)
            self.assertEqual(rows[10][:3],["2022","2023","1"])
            self.assertEqual(sum(int(r[3]) for r in rows[1:]),3339)

    def test_article_calculations(self):
        def figures(rows):
            return (len(rows), median(x["price"] for x in rows), sum(x["price"] < 10**7 for x in rows))
        april = [x for x in self.rows if x["month"] == 4]
        later = [x for x in self.rows if x["month"] > 4]
        self.assertEqual(sum(x["date"].endswith("04-01") for x in april), 1018)
        self.assertEqual(figures(april), (1097, 13772000, 439))
        self.assertEqual(figures(later), (1298, 5940000, 884))
        for y in self.work["years"]:
            self.assertGreater(figures([x for x in april if x["year"]==y])[1],
                               figures([x for x in later if x["year"]==y])[1])
        for kind, a, b in (("機器の開発・製作", (18,8794500), (138,9930902)),
                           ("試験・実験の支援", (35,27280000), (67,4730000)),
                           ("設備の保守・運転", (161,17358000), (81,5890500))):
            self.assertEqual(figures([x for x in april if x["kind"]==kind])[:2], a)
            self.assertEqual(figures([x for x in later if x["kind"]==kind])[:2], b)

    def test_periods_in_titles(self):
        self.assertEqual(sum(x["multi"] for x in self.rows), 267)
        self.assertTrue(all(x["scope"] for x in self.rows if x["multi"]))
        self.assertFalse(self.work["by_id"]["2026-541"]["multi"])
        remaining=[x for x in self.rows if not x["multi"]]
        for month, count, mid in ((4,885,11671000),(5,1243,5747500)):
            seq=[r["price"] for r in remaining if (r["month"]==4)==(month==4)]
            self.assertEqual((len(seq),median(seq)), (count,mid))

    def test_zero_price_cannot_enter(self):
        work = deepcopy(self.rows)
        work[0]["price"] = 1
        work[0]["band"] = 0 if work[0]["band"] else 1
        with self.assertRaises(ValueError):
            trade.compare(work, industry.read("contract_periods"), len(self.work["labels"]))

    def test_vendors(self):
        data = vendors.prepare(self.work,self.firms)
        self.assertEqual([len(data["rows"]),data["total"],data["omitted"]],[1008,3618,27])
        self.assertEqual(data["distribution"]["all"]["years"],[570,204,90,101])
        self.assertEqual(data["distribution"]["機器の開発・製作"]["n"],151)
        self.assertEqual(data["distribution"]["機器の開発・製作"]["years"][0],114)
        self.assertEqual(sum(r["same"] for r in data["rows"]),12)
        self.assertEqual(sum(bool(r["alternate"]) for r in data["rows"]),19)
        self.assertEqual(sum(bool(r["firm"]) for r in data["rows"]),54)
        self.assertEqual(len({v["id"] for v in data["rows"]}),1008)
        for v in data["rows"]:
            self.assertEqual(sum(v["years"]),v["count"])
            original = [r for r in self.full if r.get("vendor_id")==v["key"]]
            self.assertEqual(median(x["price"] for x in original),v["median"])
            self.assertEqual([v["earliest"],v["latest"]],[original[-1]["date"],original[0]["date"]])
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            vendors.write(data)
            lines=(Path(tmp)/vendors.FILE).read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(len(lines),1009)
            self.assertTrue(all("/nyusatsu/contracts/#party-" in x for x in lines[1:]))

    def test_vendor_disambiguation(self):
        by_name = {}
        for r in self.rows:
            if r["party"]:
                by_name.setdefault(r["party"],set()).add(r["vendor_id"])
        self.assertEqual(len(by_name["有限会社木村商店"]), 2)
        self.assertEqual(by_name["三菱スペース・ソフトウエア株式会社"], by_name["三菱電機ソフトウエア株式会社"])
        self.assertEqual(sum(1 for r in self.rows if r["company"]),603)
        self.assertEqual(sum(bool(c.get("trade_count")) for c in self.firms.values()),54)
        self.assertEqual(sum(1 for r in self.full if r["company"]),732)
        self.assertFalse(self.work["by_id"]["2022-605"]["company"])

    def test_plans(self):
        rows = self.plan["rows"]
        self.assertEqual(self.plan["near"], 37)
        self.assertEqual(self.plan["cross"], 84)
        self.assertEqual(len(rows), 121)
        self.assertEqual(self.plan["count"], {"2027-01":82,"2027-01|2027-02":1,"2027-02":33,"2027-03":5})
        self.assertTrue(all(r.get("terms") and r["quantity"] and r["due"] for r in rows))
        self.assertEqual(sum(bool(r.get("starts")) for r in rows), 70)
        self.assertIn("不整合",rows[71]["due"])
        self.assertEqual(rows[82]["due"],"未定")
        self.assertEqual(rows[46]["history"][0]["scope"],"2022〜2026年度")
        self.assertEqual(rows[46]["due"],"2029年3月末")
        self.assertIn("5年度", rows[46]["comparison"])
        self.assertFalse(rows[42]["history"])
        self.assertEqual([x["price"] for x in rows[6]["history"]],
                         [19184000, 16764000, 14641000, 13904000, 13981000])
        for r in rows:
            self.assertTrue(r["url"].endswith("#page="+str(r["page"])))
            for example in r["history"]:
                self.assertEqual(example["plan"],r["id"])

    def test_plans_after_quarter(self):
        firms, _, guides = fixtures()
        work = trade.history(firms,awards.load(list(firms.values())),guides)
        later = trade.forecast(work,guides,date(2027,4,1))
        self.assertTrue(later["previous"])
        self.assertTrue(all(x["earlier"] for x in later["rows"]))


class ResearchTest(unittest.TestCase):
    def setUp(self):
        self.firms,self.sectors,self.guides = fixtures()

    def company_timeline(self):
        firms, sectors, guides = self.firms, self.sectors, self.guides
        catalog = industry.catalog(list(firms.values()))
        hub = dict(history=trade.history(firms,awards.load(list(firms.values())),guides),
                   fund=research.fund(firms,sectors,guides), routes=routes.prepare(firms,guides),
                   sales=sales.prepare(firms,sectors,guides), updates=research.updates(firms,sectors,guides),
                   deals=deals.prepare(firms,sectors,catalog["rows"],guides))
        companies = startups.prepare(hub,firms,sectors,guides)
        hub["financing"] = financing.prepare(firms,sectors,guides,companies,hub["sales"],hub["fund"],hub["history"])
        return hub

    def test_log_semantics(self):
        page = timeline.prepare(self.company_timeline(),self.firms,self.guides)
        firms = {r["firm"]: r for r in page["rows"]}
        self.assertEqual((len(firms),page["total"],page["undated"],page["merged"]), (35,455,2,3))
        for key, log in firms.items():
            self.assertGreaterEqual(len(log["counts"]), 2)
            self.assertEqual(self.firms[key]["timeline"], len(log["events"]))
            self.assertEqual(sum(log["counts"].values()), len(log["events"]))
            days = [e["day"] for e in log["events"]]
            self.assertEqual(sorted(days,reverse=True), days)
        self.assertEqual(firms["yukiseimitsu"]["events"][-1]["day"], "")
        for key in ("qps","axelspace"):
            sale = next(e for e in firms[key]["events"] if e["kind"]=="sales")
            self.assertIn("持株会社",sale["detail"])
            self.assertIn("ホールディングス",sale["name"])
            self.assertEqual("決算発表",sale["meaning"])
        launches = [e for e in firms["ispace"]["events"] if e["kind"]=="deals"]
        self.assertFalse(any(e["key"]=="alpine-transport" for e in launches))
        merger = [e["extra_url"] for e in firms["skyperfect-jsat"]["events"]
                  if e["kind"]=="deals" and e["day"]<"2026-04-01"]
        self.assertEqual(merger, [timeline.MERGER]*3)
        self.assertEqual(firms["arkedge"]["needs"]["count"], 24)

    def test_log_examples_have_the_promised_records(self):
        page = timeline.prepare(self.company_timeline(), self.firms, self.guides)
        by_firm = {r["firm"]: r["events"] for r in page["rows"]}

        def matching(firm):
            phrase = page["focus"][firm][1]
            return [e for e in by_firm[firm] if phrase in e["title"] or phrase in e["detail"]]

        self.assertEqual([(e["kind"], e["day"]) for e in matching("arkedge")],
                         [("routes", "2026-10-26"), ("history", "2026-09-04")])
        self.assertEqual([e["day"] for e in matching("pale-blue") if e["kind"] == "deals"],
                         ["2026-12-18", "2026-10-06", "2025-12-17"])
        self.assertIn("納入準備", next(e["detail"] for e in matching("pale-blue") if e["day"] == "2026-12-16"))

    def test_log_numbers_and_termination(self):
        logs = timeline.collect(self.company_timeline(),self.firms)
        lanes = {e["kind"]:e["amount"] for e in logs["arkedge"]}
        self.assertEqual((lanes["history"],lanes["routes"],lanes["financing"],lanes["fund"]),
                         ("386,540,000円","9,999,000円","30億円",""))
        for firm in ("pale-blue","axelspace"):
            records = [e for e in logs[firm] if e["key"]=="al-lab-pbh"]
            self.assertEqual(len(records),3)
            self.assertTrue(all("解約" in e["detail"] for e in records))
        self.assertEqual(len([e for e in logs["pale-blue"] if e["day"]=="2026-12-18"]),1)
        self.assertTrue(any("termination" in e["extra_link"] for e in logs["pale-blue"]))

    def test_log_claiming_same_release_needs_matching_date(self):
        hub = self.company_timeline()
        r = next(x for x in hub["updates"]["rows"] if x["id"]=="ispace-bridgestone-rover-tire")
        r["date"] = "2026-12-16"
        with self.assertRaisesRegex(ValueError,"同じ出来事"):
            timeline.collect(hub,self.firms)

    def test_log_file(self):
        page = timeline.prepare(self.company_timeline(),self.firms,self.guides)
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            timeline.write(page)
            with (Path(tmp)/timeline.FILE).open(encoding="utf-8-sig", newline="") as f:
                result = list(csv.DictReader(f))
        self.assertEqual(len(result),len({r["年表"] for r in result}))
        self.assertEqual(len(result),page["total"])
        for row in result:
            self.assertEqual(list(row),page["columns"])
            self.assertNotIn(None,row.values())
            self.assertTrue(row["出典"].startswith("https://"))
            self.assertTrue(row["詳しく読む"].startswith(config.SITE_BASE_URL+"/"))
            self.assertEqual(bool(row["公表金額・単位"]),bool(row["金額の意味"]))

    def test_material_work_agrees_with_each_award_and_pdf(self):
        src = industry.read("questions/materials")
        samples = [e for r in src["rows"] for e in r["evidence"] if "record" in e]
        self.assertEqual(len({e["record"] for e in samples}), 6)
        hub = self.company_timeline()
        pages = {"materials": src}
        answers.check_awards(pages, hub)
        for sample in samples:
            original = sample.copy()
            for key, wrong in (("text", "100円"), ("record", "missing"), ("refs", [])):
                sample[key] = wrong
                with self.assertRaisesRegex(ValueError, "契約例"):
                    answers.check_awards(pages, hub)
                sample.update(original)

    def test_material_examples_and_sources(self):
        src = industry.read("questions/materials")
        samples = {r["id"]:r for r in src["rows"] if "comparison" in r}
        self.assertEqual(set(samples),{"film-code","resin-cure","cfrp-test"})
        for row in samples.values():
            answers.validate_comparison(row)
        film = samples["film-code"]["comparison"]
        listing = industry.read("qualified_suppliers")
        thermal = next(m for m in listing["groups"] if m["id"]=="thermal")
        self.assertEqual(film["rows"][-1][1:], [thermal["rows"][0]["expiry"]]*2)
        samples["cfrp-test"]["comparison"]["sources"][1]="https://example.org/"
        with self.assertRaisesRegex(ValueError,"比較表"):
            answers.validate_comparison(samples["cfrp-test"])

    def test_glossary(self):
        page=terms.prepare(self.guides)
        self.assertEqual([g["n"] for g in page["groups"].values()],[6]*6)
        rows={r["id"]:r for r in page["rows"]}
        self.assertEqual(list(rows)[0],"gps")
        self.assertEqual(rows["gps"]["english"],"Global Positioning System")
        self.assertEqual(rows["sar"]["topic"],"earth")
        self.assertEqual(rows["imu"]["topic"],"attitude")
        self.assertEqual(rows["em"]["topic"],"test")
        self.assertEqual(rows["rfp"]["topic"],"trade")
        self.assertEqual(len(page["datasets"][0]["hasDefinedTerm"]),36)
        self.assertTrue(all(r["url"].startswith("https://") and len(r["related"])==2 for r in rows.values()))
        self.assertTrue(all(r["question"].endswith("。") for r in rows.values()))
        self.assertNotIn("今回の採択",page["image"]["caption"])

    def test_startups_scope_and_identity(self):
        history=trade.history(self.firms,awards.load(list(self.firms.values())),self.guides)
        fund=research.fund(self.firms,self.sectors,self.guides)
        page=startups.prepare({"fund":fund,"history":history},self.firms,self.sectors,self.guides)
        rows={r["id"]:r for r in page["rows"]}
        self.assertEqual((len(rows),page["core"],page["outside"],page["in_directory"]),(27,21,6,14))
        self.assertEqual(sum(page["by_pref"].values()),len(rows))
        self.assertEqual(page["sites"],25)
        self.assertEqual(len({r["registry"]["number"] for r in rows.values()}),len(rows))
        self.assertEqual(rows["startup-arkedge"]["registry"]["number"],"1010001193527")
        for row in rows.values():
            self.assertTrue(row["area"].startswith(row["pref"]))
            self.assertIn(row["registry"]["number"],row["search"])
            self.assertIn(row["area"],row["search"])
            self.assertEqual(row["registry"]["url"].split("=")[-1],row["registry"]["number"])
            if row.get("announcement"):
                self.assertNotIn("公式",row["site_label"])
            if row["contracts"]:
                self.assertEqual(row["number"],row["registry"]["number"])
        self.assertEqual((page["grants"],page["contracts"],page["overlap"]),(14,7,2))
        self.assertEqual([r["firm"] for r in rows.values() if r["contracts"] and r["grants"]],["arkedge","pale-blue"])
        self.assertEqual(sum(len(r["grants"]) for r in rows.values()),19)
        self.assertEqual(sum(len(r["contracts"]) for r in rows.values()),7)
        self.assertEqual(rows["startup-abeja"]["contracts"][0]["price"],4400000)
        inputs = dict(startups=page, fund=fund, history=history, routes=routes.prepare(self.firms,self.guides))
        story = startups.lunar_example(inputs)
        self.assertEqual((story["grant"]["id"],story["receiver"]["no"],story["rover"]["no"]), ("fund-16",807,1878))
        story["rover"]["number"] = "0000000000000"
        with self.assertRaises(ValueError):
            startups.lunar_example(inputs)
        self.assertFalse(rows["startup-astroscale"].get("firm"))
        self.assertFalse(self.firms["astroscale"].get("startup"))
        for field,source in [("grants",fund),("contracts",history)]:
            for r in rows.values():
                self.assertEqual([x["id"] for x in r[field]],
                                 [x["id"] for x in source["rows"] if x.get("startup")==r["id"]])
        self.assertEqual(startups.normalize("株式会社 ＡＢＥＪＡ"),startups.normalize("株式会社abeja"))
        self.assertNotEqual(startups.normalize("株式会社ＡＢＥＪＡ"),startups.normalize("ABEJA株式会社"))

    def test_fund_unique(self):
        data = research.fund(self.firms,self.sectors,self.guides)
        self.assertEqual(len(data["rows"]),188)
        self.assertEqual((data["calls"],data["adopted"],len(data["none"]),len(data["pending"])),(70,56,2,12))
        self.assertEqual([m["total"] for m in data["table"]],[55,112,21])
        self.assertEqual(data["seen_companies"],41)
        self.assertEqual(sum(bool(x.get("company")) for x in data["rows"]),64)
        who = Counter(x["who"] for x in data["rows"])
        self.assertEqual(who["国立大学法人東京大学"],5)
        for k in ("国立大学法人京都大学","国立大学法人横浜国立大学"):
            self.assertEqual(who[k],2)
        self.assertEqual(len({x["pdf"] for x in data["rows"]}),len(data["rows"]))

    def test_schedules_count_projects_not_booklet_pages(self):
        fund = research.fund(self.firms,self.sectors,self.guides)
        schedule = fund["schedule"]
        self.assertEqual((schedule["count"],schedule["sheets"],schedule["waiting"],schedule["other"]),(160,159,7,21))
        self.assertEqual((schedule["peak"],schedule["max"]),("2029",51))
        self.assertEqual(sum(v for _,v in schedule["years"]),160)
        rows = {r["id"]:r for r in fund["rows"]}
        links = [r["plan"]["url"] for r in rows.values() if "stop" in r["plan"]]
        self.assertEqual(len(set(links)),159)
        self.assertEqual(rows["fund-46"]["plan"],rows["fund-47"]["plan"])
        self.assertTrue(rows["fund-46"]["plan"]["url"].endswith("#page=35"))
        self.assertNotEqual(rows["fund-46"]["pdf"],rows["fund-47"]["pdf"])
        self.assertEqual(rows["fund-142"]["plan"]["start"],"補助金交付決定日")
        self.assertTrue(rows["fund-59"]["plan"]["annotated"])
        self.assertIn("8年間", rows["fund-59"]["plan"]["status"])
        self.assertEqual(rows["fund-59"]["plan"]["stop"], "2033年3月")
        self.assertEqual(rows["fund-85"]["plan"]["start"],"2026年")
        self.assertEqual(rows["fund-152"]["plan"]["stop"],"2028年2月29日")
        self.assertIn("TWC",rows["fund-51"]["search"])
        self.assertEqual(rows["fund-51"]["org"],"太陽金網株式会社")
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            fund_periods.write(fund)
            with (Path(tmp)/fund_periods.FILE).open(encoding="utf-8-sig", newline="") as stream:
                result=list(csv.DictReader(stream))
        self.assertEqual(len(result),188)
        self.assertEqual(sum("8年間" in x["冊子の掲載状況"] for x in result), 1)
        self.assertEqual(sum(bool(x["終了予定"]) for x in result),160)
        self.assertTrue(all(bool(x["採択結果"]) and bool(x["課題ページ"]) for x in result))
        self.assertEqual(sum(not x["開始予定"] and bool(x["PR資料または目次"]) for x in result),7)

    def test_schedule_rejects_missing_page_or_inconsistent_organization(self):
        project = research.fund(self.firms,self.sectors,self.guides)
        raw = industry.read("fund_schedules")
        rows = raw["books"]["2"]["rows"]
        with patch.object(industry,"read",return_value=raw):
            rows[0][2] = "未確認の機関"
            with self.assertRaisesRegex(ValueError,"代表機関"):
                fund_periods.attach(project["rows"],project["checked"])
            rows.pop(0)
            with self.assertRaisesRegex(ValueError,"版とページ"):
                fund_periods.attach(project["rows"],project["checked"])
        for date_str in ("2027-02-29","2027-13","2035","grant"):
            with self.assertRaises(ValueError):
                fund_periods.format_period(date_str,end=True)

    def test_fund_aggregation(self):
        data = research.fund(self.firms,self.sectors,self.guides)
        statistics_index.aggregate(data,data["source_calls"])
        self.assertEqual(len(data["holders"]),134)
        self.assertEqual(len(data["repeated"]),32)
        self.assertEqual(len({v["target"] for v in data["holders"]}),134)
        self.assertEqual(sum(x["count"] for x in data["holders"]),188)
        self.assertEqual(sum(x["count"] is None for x in data["topics"]),12)
        self.assertEqual(sum(x["count"]==0 for x in data["topics"]),2)
        self.assertEqual(sum(x["holders"] is None for x in data["topics"]),12)
        self.assertEqual(sum(bool(x["target"]) for x in data["topics"]),56)
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            statistics_index.write_fund(data)
            for n,path in zip((70,134),data["sheets"]):
                lines=(Path(tmp)/path).read_text(encoding="utf-8-sig").splitlines()
                self.assertEqual(len(lines),n+1)
                self.assertTrue(all("https://fund.jaxa.jp/" in x for x in lines[1:]))

    def test_brief_keeps_a_domestic_announcement(self):
        news=research.updates(self.firms,self.sectors,self.guides)
        self.assertEqual(news["origins"],{"国内":27,"海外":5})
        month = next(m for m in news["months"] if m["key"]=="2026-12")
        self.assertEqual(month["label"], "2026年12月")
        self.assertEqual(month["count"], 17)
        groups = month["groups"]
        ids = [r["id"] for group in groups.values() for r in group]
        self.assertEqual(len(set(ids)),month["count"])
        self.assertEqual([r["id"] for r in groups["基本合意の続報"]], ["iddk-jamss-lab"])
        self.assertEqual(len(groups["企業間の提携・共同検討"]), 8)
        self.assertEqual(len(groups["開発・サービス契約"]), 3)
        self.assertIn("pacific-synspective-flood",ids)
        self.assertNotIn("pale-blue-axelspace-termination",ids)
        self.assertTrue(all(r["date"].startswith(month["key"]) and r["origin"]=="国内"
                            for group in groups.values() for r in group))
        self.assertEqual(len(news["digest"]),3)
        self.assertIn("国内",{x["origin"] for x in news["digest"]})
        self.assertEqual([r["date"] for r in news["rows"]],sorted((r["date"] for r in news["rows"]),reverse=True))
        self.assertEqual(len(set(r["url"] for r in news["rows"])),len(news["rows"]))
        self.assertEqual([r["id"] for r in news["rows"][:2]],[r["id"] for r in news["digest"][:2]])

    def test_joins_are_evidenced(self):
        cases = research.cases(self.firms,self.sectors,self.guides)
        news = research.updates(self.firms,self.sectors,self.guides)
        research.fund(self.firms,self.sectors,self.guides)
        research.connect(self.firms)
        self.assertEqual(len(cases["fields"]),10)
        self.assertTrue(all(r["limit"] and r["question"] for r in cases["rows"]))
        self.assertTrue(any("期待" in r["title"] for r in cases["rows"]))
        self.assertTrue(set(("projects","needs")).issubset(self.firms["arkedge"]["proof"]))
        for r in news["rows"]:
            if r["company"]:
                self.assertIn("updates",self.firms[r["company"]]["proof"])
            if r.get("related") and r["related"][0].startswith("industry/fund/#") and r["company"]:
                self.assertIn(r["related"][0].split("#")[1],
                              {x["id"] for x in self.firms[r["company"]]["projects"]})

    def test_funding_is_an_announcement_list(self):
        history=trade.history(self.firms,awards.load(list(self.firms.values())),self.guides)
        grant=research.fund(self.firms,self.sectors,self.guides)
        companies=startups.prepare({"fund":grant,"history":history},self.firms,self.sectors,self.guides)
        annual=sales.prepare(self.firms,self.sectors,self.guides)
        page=financing.prepare(self.firms,self.sectors,self.guides,companies,annual,grant,history)
        self.assertEqual((len(page["rows"]),page["firms"],page["previous"],page["undisclosed"]),(25,23,3,4))
        self.assertEqual(sum("financing" in c for c in self.firms.values()),12)
        self.assertEqual(sum("financing" in c for c in companies["rows"]),5)
        self.assertEqual(sum("financing" in c and "startup" in c for c in self.firms.values()),4)
        articles={r["id"]:r for r in page["rows"]}
        june=articles["space-bd-20260617"]
        self.assertEqual((june["aggregate"],june["amount"]),("prior","35億円超"))
        self.assertEqual(june["related"][0][0],"space-bd-20260123")
        self.assertEqual(articles["mjolnir-20260529"]["aggregate"],"ceiling")
        self.assertEqual([x["code"] for x in page["listings"]],["9348","186A","290A","402A","464A"])
        self.assertEqual(page["listings"][-1]["sales"],"sales-qps")

    def test_financing_public_work_by_organization(self):
        history=trade.history(self.firms,awards.load(list(self.firms.values())),self.guides)
        grant=research.fund(self.firms,self.sectors,self.guides)
        source=industry.read("company_funding")
        idx={}
        for r in reversed(source["rows"]):
            idx.setdefault(r["title"],[]).append(r)
        orgs=source["organizations"]
        data=financing.compare(orgs,idx,grant,history)
        self.assertEqual((len(data["rows"]),len(data["others"]),data["funded"],data["vendors"],data["both"]),
                         (11,12,11,4,4))
        self.assertEqual(Counter(e["label"] for _,_,e in data["events"]),
                         {"基金採択":17, "競争入札":12, "資金調達":25})
        self.assertEqual(len({e["path"] for _,_,e in data["events"]}),54)
        self.assertTrue(all(not e["amount"] for _,_,e in data["events"] if e["label"]=="基金採択"))
        seq=next(r["timeline"] for r in data["rows"] if r["firm"]=="solafune")
        self.assertEqual([r["amount"] for r in seq],["","4,785,000円","50億円超","44,000,000円"])
        self.assertEqual([r["date"] for r in seq],sorted(r["date"] for r in seq))
        self.assertEqual(set(r["track"] for r in grant["rows"] if "track" in r),{x["id"] for x in data["rows"]})
        self.assertEqual(sum("track" in r for r in history["rows"]),12)
        with TemporaryDirectory() as tmp, patch.object(config,"DIST_DIR",Path(tmp)):
            (Path(tmp)/financing.PATH).mkdir(parents=True)
            financing.write_comparison(data,source["checked"])
            with (Path(tmp)/financing.TIMELINE).open(encoding="utf-8-sig") as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),54)
            self.assertTrue(all(r["資料"].startswith("https://") and r["UCHU"].startswith(config.SITE_BASE_URL)
                                and r["資料確認日"]==source["checked"] for r in rows))
        orgs["Solafune"]["number"]=orgs["Space BD"]["number"]
        with self.assertRaisesRegex(ValueError,"法人番号"):
            financing.compare(orgs,idx,grant,history)

    def test_business_sales(self):
        data=sales.prepare(self.firms,self.sectors,self.guides)
        self.assertEqual(len(data["rows"]),6)
        self.assertEqual(sum(r["segment"] for r in data["rows"]),1)
        syn=next(r for r in data["rows"] if r["firm"]=="synspective")
        self.assertEqual((syn["value_oku"],syn["subsidy_oku"],syn["metric"]["oku"]),("23.77","37.64","61.41"))
        self.assertTrue(next(r for r in data["rows"] if r["firm"]=="qps")["group"])
        self.assertEqual(sales.display(549500,"千円"),"5.50")
        self.assertEqual([x["op_oku"] for x in data["rows"]],
                         ["-115.80","-99.75","-8.33","-41.38","-38.23","241.44"])
        self.assertEqual([x.get("backlog_oku") for x in data["rows"]],
                         ["150.25","274.35","751.55","249.61","533.75",None])
        self.assertEqual([x.get("followup",{}).get("oku") for x in data["rows"]],
                         [None,"286.44",None,"1,205.65","517.59",None])
        self.assertEqual(data["rows"][4]["unit"],"千円")
        self.assertEqual(data["rows"][4]["followup"]["unit"],"百万円")
        self.assertNotIn("backlog_oku",data["rows"][-1])

    def test_domestic_flights_exclude_static_tests_and_keep_roles(self):
        photos=industry.read("photos")["sites"]
        history=industry.read("rocket_history")
        page=japan_results.prepare(history,photos)
        flights=page["rows"]
        self.assertEqual((len(flights),page["success"],page["failures"]),(84,76,8))
        self.assertEqual([r["date"] for r in flights],sorted([r["date"] for r in flights],reverse=True))
        self.assertEqual(sum(y["failures"] for y in page["years"]),8)
        self.assertEqual(sum(v["total"] for v in page["launchers"]),84)
        self.assertFalse(any("試験の経過" in r["kind"] for r in flights))
        lookup={r["id"]:r for r in flights}
        self.assertEqual(lookup["h2a-5"]["owner"],"宇宙開発事業団")
        self.assertEqual(lookup["h2a-6"]["result"],"失敗")
        for key in ["h2a-12","h2b-3","h3-9","ss520-5"]:
            self.assertEqual(lookup[key]["owner"],"JAXA")
        for key in ["h2a-13","h2b-4"]:
            self.assertEqual(lookup[key]["owner"],"三菱重工業")
        self.assertIn("三菱重工業",lookup["h3-9"]["note"])
        self.assertFalse(lookup["h3-6"]["note"])
        self.assertEqual(lookup["ss520-4"]["result"],"失敗")
        self.assertEqual(lookup["mv-5"]["owner"],"宇宙科学研究所")
        with TemporaryDirectory() as tmp,patch.object(config,"DIST_DIR",Path(tmp)):
            japan_results.write(page)
            with (Path(tmp)/japan_results.FILE).open(encoding="utf-8-sig") as f:
                rows=list(csv.reader(f))[1:]
            self.assertEqual(len(rows),84)
            self.assertEqual(sum(row[6]=="失敗" for row in rows),8)
            self.assertTrue(all(row[8].startswith("https://") for row in rows))
        first=history["rockets"]["H3"][0]
        for wrong in [{"result":"予定"},{"date_jst":"2027-01-11"},{"unit":"3号機"}]:
            broken=deepcopy(history)
            broken["rockets"]["H3"][0]=dict(first,**wrong)
            with self.assertRaises(ValueError):
                japan_results.prepare(broken,photos)

    def test_qualified_parts_are_source_rows_not_sales(self):
        page=dict(checked="2027-01-01",path=qualified.PATH,datasets=[])
        qualified.prepare(page)
        z=page["qualified"]
        self.assertEqual((len(z["groups"]),len(z["makers"]),z["count"],z["items"],z["missing"]),
                         (13,23,30,103,1))
        inductors=next(g for g in z["groups"] if g["id"]=="coil")
        self.assertEqual((inductors["total"],inductors["n"]),(10,2))
        self.assertEqual(sum(g["total"] for g in z["groups"]),103)
        with TemporaryDirectory() as tmp,patch.object(config,"DIST_DIR",Path(tmp)):
            (Path(tmp)/qualified.PATH).mkdir(parents=True)
            qualified.write(z)
            with (Path(tmp)/qualified.FILE).open(encoding="utf-8-sig") as f:
                rows=list(csv.reader(f))[1:]
                self.assertEqual(sum(int(x[3]) for x in rows),103)
                self.assertEqual([x[1] for x in rows if not x[2]],["HIREC株式会社"])
        z["groups"][0]["rows"].append(z["groups"][0]["rows"][0])
        with patch.object(industry,"read",return_value=z),self.assertRaises(ValueError):
            qualified.prepare(page)

    def test_questions_sources_and_expiration(self):
        firms, _, guides = fixtures()
        testing = labs.prepare(list(firms.values()),[dict(slug=k) for k in guides])
        now = datetime(2027,1,1,tzinfo=config.JST)
        pages = answers.prepare(guides,testing,now)
        rows = [r for p in pages.values() for r in p["rows"]]
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertTrue(all(len(p["rows"])>=6 for p in pages.values()))
        self.assertTrue(all(r["refs"]>=2 for r in rows))
        self.assertEqual(next(r for r in rows if r["id"]=="test-cost")["lab"]["total"],240000)
        plan = next(r for r in rows if r["id"]=="remote-site")["plan"]
        self.assertEqual(plan["total"], 42000)
        self.assertEqual(plan["support"], 33000)
        self.assertEqual(plan["terminals"][0][1], 0)
        self.assertEqual([r[1] for r in plan["fees"]], [9000,23000,39000,73000,173000,207000])
        for u in ("http://example.org","https://a@b.jp/","https://uchu.monster/"):
            with self.assertRaises(ValueError):
                answers.validate_source("資料",u)
        record = {"id":"q","dates":[["1日","2027-01-03"],["時刻指定","2027-01-03T16:00:00+09:00"]]}
        answers.timeline(record,datetime(2027,1,3,16,tzinfo=config.JST))
        self.assertEqual([x["past"] for x in record["deadlines"]],[False,True])
        with self.assertRaises(ValueError):
            answers.timeline({"id":"q","dates":[["時刻","2027-01-03T12:00:00"]]},now)


    def test_occupations(self):
        companies, _, guides = fixtures()
        now = datetime(2027,1,1,tzinfo=config.JST)
        sample = occupations.prepare(companies,guides,now)
        items = sample["rows"]
        self.assertEqual(len(items),26)
        self.assertEqual(len({r["url"] for r in items}),26)
        self.assertEqual(len(sample["employers"]),10)
        self.assertEqual(sample["transfer"],8)
        self.assertEqual(sum(bool(c.get("roles")) for c in companies.values()),9)
        self.assertIn("アストロスケール", companies["astroscale"]["roles"][0][0])
        self.assertNotIn("本文の",sample["image"]["caption"])
        self.assertIn("本文の",guides["space-order-cycle-cashflow"]["img"]["caption"])
        record = next(x for x in items if x["id"]=="jaxa-graduate")
        self.assertEqual([d["past"] for d in record["deadlines"]],[False,False])
        with TemporaryDirectory() as tmp,patch.object(config,"DIST_DIR",Path(tmp)):
            occupations.write(sample)
            with (Path(tmp)/sample["file"]).open(encoding="utf-8-sig") as f:
                content=list(csv.reader(f))
            self.assertEqual(len(content),27)
            self.assertTrue(all(len(r)==len(occupations.HEAD) for r in content))

    def test_answer_calendars_use_matching_deadlines(self):
        now = datetime(2027, 1, 1, tzinfo=config.JST)
        row = dict(id="call", dates=[["県の募集","2027-01-15"]], calendars=["local"])
        answers.timeline(row, now)
        pages = {"guide":{"rows":[row]}}
        record = dict(id="local", expires="2027-01-16T00:00:00+09:00", calendar="calendar/local.ics")
        answers.attach_calendars(pages, {"rows":[record]}, {"events":[]})
        self.assertEqual(row["deadlines"][0]["calendar"], record["calendar"])
        for key,value in [("expires","2027-01-15T12:00:00+09:00"), ("calendar","")]:
            with self.assertRaises(ValueError):
                answers.attach_calendars(pages, {"rows":[{**record,key:value}]}, {"events":[]})

    def test_budgets_keep_different_scopes_apart(self):
        data = budget.prepare(self.guides,self.sectors)
        baseline = data["views"]["base"]
        request = data["views"]["request"]
        self.assertEqual((len(baseline["rows"]),len(request["rows"])),(12,13))
        self.assertEqual((baseline["footer"]["amount"],baseline["footer"]["parts"]),(10446,[4967,5043,436]))
        self.assertEqual((request["footer"]["amount"],request["footer"]["parts"]),(10791,[5032,5357,401]))
        self.assertEqual({x["name"] for x in request["rows"] if x["pending"]},{"農林水産省","国土交通省","防衛省"})
        self.assertEqual([x["total"] for x in data["summary"]["history"]],[5219,6119,8945,9365,10446])
        self.assertIsNone(data["summary"]["history"][2]["fund"])
        self.assertEqual(sum(x["parts"][2] or 0 for x in request["rows"]),402)
        self.assertEqual(next(x for x in request["rows"] if x["name"]=="デジタル庁")["amount"],0)

    def test_budget_individual_programs(self):
        data = budget.prepare(self.guides,self.sectors)
        programs = {x["id"]:x for x in data["rows"]}
        self.assertEqual(len(programs),9)
        self.assertEqual(len({x["id"] for s in self.sectors.values() for x in s.get("budget",[])}),9)
        self.assertEqual([(x["million"],x["estimate"]) for x in data["rows"] if x.get("estimate")],
                         [(12995,650),(500,20)])
        self.assertEqual([programs[k]["value"] for k in ("plan-launch-purchase","plan-michibiki-dev","plan-fund-share")],
                         ["129.95","328.23","84.82"])
        self.assertTrue(all("precision" in r and r["precision"] in ("億円","百万円") for r in data["rows"]))
        self.assertEqual((programs["plan-weather"]["value"],programs["plan-radar-services"]["value"]),("69.94","2.6"))
        self.assertEqual(sum("goal_url" in x for x in data["rows"]),5)
        for x in data["rows"]:
            self.assertTrue(x["url"].endswith(f'#page={x["page"]}'))

    def test_budget_csv_keeps_zero_and_blank(self):
        import csv
        data = budget.prepare(self.guides,self.sectors)
        with TemporaryDirectory() as dst, patch.object(config, "DIST_DIR",Path(dst)):
            budget.write(data)
            def rows(filename):
                with (Path(dst)/filename).open(encoding="utf-8-sig") as stream:
                    return list(csv.reader(stream))[1:]
            offices = rows(budget.COMPARISON)
            dates = rows(budget.HISTORY)
            self.assertEqual((len(offices),len(dates)),(13,5))
            self.assertEqual(next(x for x in offices if x[0]=="デジタル庁")[1:5],["0","0","0",""])
            self.assertEqual(next(x for x in offices if x[0]=="防災庁")[6:10],["","","",""])
            self.assertEqual(dates[2][1:5],["4336","4609","","8945"])
            self.assertEqual(dates[3][1:5],["4160","4761","445","9365"])

    def test_earth_access_and_examples(self):
        examples = research.cases(self.firms, self.sectors, self.guides)
        data = earth.prepare(examples,self.guides)
        by = {x["id"]:x for x in data["rows"]}
        self.assertEqual(len(by),13)
        self.assertEqual(set(by)-{x["id"] for x in by.values() if '地球観測' in x["search"]},{"gsi-photo","tourism-flow"})
        self.assertNotIn("jaxa-gportal",by)
        self.assertEqual(data["access"]["登録なしで取得"],6)
        self.assertEqual([x["m"] for x in data["steps"]],[10,30,250,5000])
        self.assertEqual(sum("sample" in x for x in examples["rows"]),9)
        for x in examples["rows"]:
            if "sample" in x:
                examples_for_dataset=by[x["sample"]["id"]]["related"]
                self.assertIn(x["id"],[c["id"] for c in examples_for_dataset])
        self.assertIn("登録", by["sentinel-2"]["login"]["download"])
        self.assertIn("衛星画像を使わず",by["tourism-flow"]["satellite"])

    def test_earth_requires_caveats_and_originals(self):
        examples = research.cases(self.firms, self.sectors, self.guides)
        for field in ("cannot","steps","terms","sources"):
            data=industry.read("earth_data")
            data["paths"][0][field]=None
            with patch.object(industry,"read",return_value=data):
                with self.assertRaises(ValueError):
                    earth.prepare(examples,self.guides)


    def test_checked_registry(self):
        registry = industry.read("company_registry")
        research.attach_registry(self.firms, registry)
        self.assertTrue(self.firms["arkedge"]["registry"]["url"].endswith("=1010001193527"))
        self.assertGreaterEqual(len(registry["numbers"]), 75)
        for number in ("1010001193526", "0010001193527", registry["numbers"]["nec"]):
            registry["numbers"]["arkedge"] = number
            with self.assertRaises(ValueError):
                research.attach_registry(self.firms, registry)

    def test_reject_bad_refs(self):
        row = {"title":"資料","id":"record-a","url":"https://www.jaxa.jp/","date":"2026-12-28"}
        for items in [[row,row],[dict(row,url="/bad")],[dict(row,date="2027-01-04")]]:
            with self.assertRaises(ValueError):
                research.validate(items,"2027-01-01")


class AgendaTest(unittest.TestCase):
    def test_direct(self):
        raw = bids.with_direct({})
        self.assertGreaterEqual(len(raw), 6)
        key = "gsi-gnss-maintenance-fy2027"
        copy = dict(raw[key])
        seen = {"dup":dict(name="【国土地理院】" + copy["official"], issued=copy["issued"], url="https://example.org/")}
        self.assertNotIn("dup", bids.with_direct(seen))
        seen["dup"]["correction"] = "https://example.org/changed"
        self.assertNotIn(key, bids.with_direct(seen))
        def status(month, day):
            now = datetime(2027,month,day,16,tzinfo=config.JST)
            return next(x for x in build.prepare_procurement(raw, now)["rows"] if x["id"] == key)
        self.assertEqual(status(1,20)["next_date"], "2027-01-21")
        self.assertEqual(status(1,21)["state"], "follow")
        self.assertEqual(status(1,21)["next_date"], "2027-02-24")
        self.assertEqual(status(2,24)["state"], "closed")

    def test_clock(self):
        self.assertEqual(agenda.cutoff("2027-01-02").isoformat(),"2027-01-03T00:00:00+09:00")
        with self.assertRaises(ValueError):
            agenda.parse("2027-01-02T03:00:00")
        with self.assertRaises(ValueError):
            agenda.parse("2027-01-02T03:00:00+08:00")

    def test_icalendar(self):
        with TemporaryDirectory() as tmp,patch.object(config,"DIST_DIR",Path(tmp)):
            now=datetime(2027,1,1,9,tzinfo=config.JST)
            groups=agenda.special_dates(industry.read("space_dates")["events"],now,build.Site._ics_esc)
            calls=agenda.call_dates(industry.read("space_dates")["calls"],now,build.Site._ics_esc)
            self.assertTrue(all(x["deadline_kind"] and x["at"] == x["deadline"] for x in calls))
            groups.extend(calls)
            self.assertGreaterEqual(len(groups),20)
            for r in groups:
                if r["past"]:
                    self.assertFalse(r["calendar"])
                    continue
                raw=(Path(tmp)/r["calendar"]).read_bytes()
                self.assertTrue(raw.endswith(b"END:VCALENDAR\r\n"))
                self.assertTrue(all(len(line)<=75 for line in raw.split(b"\r\n")))
                text=raw.decode().replace("\r\n ","")
                self.assertIn("URL:"+r["url"]+"\r\n",text)
                if r["clock"]:
                    self.assertIn("DTSTART:",text)
                    self.assertNotIn("VALUE=DATE",text)
                else:
                    self.assertIn("DTSTART;VALUE=DATE:"+r["at"].replace("-",""),text)
                if r["deadline_kind"]:
                    self.assertNotIn("DTEND",text)
            self.assertTrue(any(not r["deadline_kind"] and r.get("use_start") for r in groups))
            first=next(r for r in groups if r["id"]=="crossu-meetup-202701")
            self.assertIn("DTSTART:20270107T030000Z",(Path(tmp)/first["calendar"]).read_text())
            self.assertFalse(agenda.write_date(first,first["at"],"申込",agenda.cutoff(first["at"]),build.Site._ics_esc))


if __name__ == "__main__":
    unittest.main()
