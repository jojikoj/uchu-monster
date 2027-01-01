/* サイト内検索。文字列はページ内と静的な索引だけで照合する。 */
(() => {
  "use strict";
  const one = (q, root = document) => root.querySelector(q);
  const all = (q, root = document) => Array.from(root.querySelectorAll(q));
  function el(tag, value, cls) {
    const item = document.createElement(tag);
    if (cls) item.className = cls;
    if (value) item.textContent = value;
    return item;
  }
  function track(event, data = {}) {
    if (typeof window.gtag === "function") window.gtag("event", event, data);
  }
  function norm(t) {
    return t.normalize("NFKC").toLowerCase()
      .replace(/[ぁ-ゖ]/g, c => String.fromCharCode(c.charCodeAt(0) + 96))
      .replace(/[‐‑‒–—－]/g, "-")
      .replace(/(\d),(?=\d{3}(?!\d))/g, "$1")
      .replace(/(\d)\.0+(?!\d)/g, "$1")
      // 空白を挟んで並ぶ数値は別の仕様。NEMA17 と 0.237Nm が連結しないようにする。
      .replace(/(\d)\s+(?=\d)/g, "$1、")
      .replace(/[\s・·⋅/|｜\-()（）]/g, "")
      .replace(/(^|[^0-9])\.|\.(?![0-9])/g, "$1")
      .replace(/ネジ/g, "螺子").replace(/バネ/g, "発条").replace(/発條/g, "発条")
      .replace(/打チ?上ゲ|打上/g, "打上").replace(/見積リ|見積モリ/g, "見積")
      .replace(/メッキ/g, "鍍金").replace(/カーボン繊維/g, "炭素繊維")
      .replace(/アルミニウム/g, "アルミ");
  }
  function terms(query) {
    return query.trim().normalize("NFKC")
      .replace(/(\d),(?=\d{3}(?!\d))/g, "$1")
      .replace(/\b(PBR|SAPJ|ASXB|MBF|HA|TA|MTX|NZ|CWS|ARW)\s+(?=\d)/gi,"$1")
      .replace(/(\d)\s+(?=(?:mm|cm|mAh|V|Ω|g|kg|W|MHz|GHz|mN|mNm|Nmm|Nms|Nm)\b)/gi,"$1")
      .split(/[\s、，,]+/).map(norm)
      .map(t => t === "宇宙部品" ? "部品" : t === "衛星部品" ? "衛星 部品" : t)
      .flatMap(t => t.split(" ")).filter(Boolean);
  }
  // アルファベットの略称は、社名の途中や空白を消した語の境界には当てない。
  // 「NPM High-Tech」の一部が「MHI」になってしまうため、元の語も保持する。
  function searchKey(raw) {
    const literal = raw.normalize("NFKC").toLowerCase().replace(/[‐‑‒–—－]/g, "-");
    const latin = new Set(literal.match(/[a-z0-9]+/g));
    // D-Orbit のように社名の中にハイフンがある場合に限り、つないだ綴りも認識する。
    if (literal.includes("-")) {
      for (const token of literal.match(/[a-z]+(?:-[a-z]+)+/g) || []) latin.add(token.replaceAll("-", ""));
    }
    return {flat:norm(raw), latin};
  }
  const variants = new Map(), normalizedVariants = new Map();
  for (const group of [
    ["三菱重工業","三菱重工","MHI"], ["ispace","アイスペース"], ["アクセルスペース","Axelspace"],
    ["iQPS","QPS研究所"], ["Synspective","シンスペクティブ"], ["IST","インターステラテクノロジズ"],
    ["ArkEdge","アークエッジ"], ["アストロスケール","Astroscale"], ["スカパーJSAT","スカパー・ジェイサット"],
    ["JAMSS","有人宇宙システム"], ["IBM","アイ・ビー・エム"], ["AES","エイ・イー・エス"], ["SED","宇宙技術開発"],
    ["スーパーコンピュータ","スーパーコンピューター","スパコン"], ["ソフトウェア","ソフトウエア"],
    ["五軸加工","5軸加工"], ["五軸","5軸"], ["三次元測定機","CMM"], ["陽極酸化","アルマイト"],
    ["熱真空試験","熱真空","TVAC"], ["NDT","NDI","非破壊検査"], ["EMC","電磁両立性"],
    ["3Dプリンタ","3Dプリンター","3Dプリント","積層造形","3D造形"], ["MLI","多層断熱材"],
    ["CFRP","炭素繊維強化プラスチック","炭素繊維強化樹脂"], ["RW","リアクションホイール"],
    ["太陽電池パドル","太陽電池パネル","ソーラーパネル"], ["スター・トラッカー","スタートラッカ","恒星センサ"],
    ["はんだ付け","半田付け","はんだ付"], ["申し込み先","申込先","申込み先"], ["問い合わせ先","問合せ先","お問合せ先"],
    ["申し込み","申込","申込み"], ["ものづくり","モノづくり","製造業"],
    ["コネクタ","コネクター"], ["スラスタ","スラスター"], ["アクチュエータ","アクチュエーター"],
    ["ワイヤハーネス","ワイヤーハーネス"], ["CubeSat","キューブサット"], ["IMU","慣性計測装置"],
    ["GNSS","衛星測位","衛星航法"], ["SAR","合成開口レーダ"], ["QZSS","みちびき","準天頂衛星"],
    ["スペースデブリ","宇宙ごみ","宇宙ゴミ"], ["ISS","国際宇宙ステーション"], ["随契","随意契約"],
    ["宇宙ニュース","宇宙産業ニュース","業界ニュース"], ["衛星コンステ","衛星コンステレーション"],
    ["リモセン","リモートセンシング"], ["デブリ除去","宇宙ごみの除去","スペースデブリ除去"],
    ["スターリンク","Starlink"], ["契約金額","受注金額"], ["調達予定","発注予定","公告予定","入札予定"],
    ["HTV-X","新型宇宙ステーション補給機"], ["ファルコン9","Falcon 9"], ["SpaceX","スペースX","スペースエックス"], ["Rocket Lab","ロケットラボ"],
    ["JAXA","宇宙航空研究開発機構"], ["宇宙戦略基金","JAXA基金"], ["ロケット打上予定","ロケットの打ち上げ予定"], ["衛星データ","衛星のデータ"]
  ]) {
    for (const name of group) variants.set(norm(name),
      group.filter((other, i) => norm(other) !== norm(name) && group.findIndex(x => norm(x) === norm(other)) === i));
  }
  for (const [k, values] of variants) normalizedVariants.set(k,values.map(norm));
  function contains(key, w) {
    if (/^[a-z]{2,6}$/.test(w) && !/^(?:arw|sapj|mbf|pbr|asxb|mtx|cws)$/.test(w)) return key.latin.has(w);
    const text = key.flat;
    if (!/^\d/.test(w)) return text.includes(w);
    for (let i = text.indexOf(w); i !== -1; i = text.indexOf(w, i + 1)) {
      if (i === 0 || !/[\d.]/.test(text.charAt(i - 1))) return true;
    }
    return false;
  }
  function match(key, words, expand = true) {
    return words.every(w => contains(key, w) || (expand && normalizedVariants.get(w)?.some(v => contains(key, v))));
  }

  const toggle = one(".nav-toggle"), nav = one("#sidebar"), shade = one(".menu-shade");
  const narrow = window.matchMedia("(max-width: 1000px)");
  function menu(open, focus) {
    open = narrow.matches && open;
    nav.classList.toggle("open", open);
    nav.inert = narrow.matches && !open;
    shade.hidden = !open;
    one(".main-col").inert = open;
    toggle.setAttribute("aria-expanded", String(open));
    document.documentElement.classList.toggle("nav-active", open);
    if (focus) (open ? one("[data-nav-close]") : toggle).focus({preventScroll: true});
  }
  menu(false);
  narrow.addEventListener("change", () => menu(false));
  toggle.addEventListener("click", () => menu(true, true));
  [shade, one("[data-nav-close]")].forEach(b => b.addEventListener("click", () => menu(false, true)));
  nav.addEventListener("click", e => {
    if (e.target.closest("a") && narrow.matches) menu(false);
  });
  all(".side-nav a.on").forEach(a => a.setAttribute("aria-current", "page"));
  all("dialog.sheet").forEach(d => {
    one("[data-close]", d).addEventListener("click", () => d.close());
    d.addEventListener("click", e => {
      const box = d.getBoundingClientRect();
      if (e.target === d && (e.clientX < box.left || e.clientX > box.right ||
          e.clientY < box.top || e.clientY > box.bottom)) d.close();
    });
    d.addEventListener("close", () => {
      if (d._returnTo && d._returnTo.isConnected && !d._returnTo.hidden)
        d._returnTo.focus({preventScroll: true});
    });
  });
  all("[data-print]").forEach(b => b.addEventListener("click", () => window.print()));
  const root = one("[data-search-root]"), sheet = one(".search-sheet");
  const input = one("#global-query"), results = one("#search-results");
  const report = one(".search-report [role=status]"), list = one(".search-body");
  let expand = true, index, generation = 0, group = "", additions = false;
  function hideSearch() {
    generation++;
    results.hidden = true;
    if (sheet?.open) sheet.close();
  }
  function loadIndex() {
    if (!index) index = fetch(root.dataset.index, {credentials: "omit"}).then(r => {
      if (!r.ok) throw Error("検索データを取得できません");
      return r.json();
    }).then(rows => rows.map(([type, name, path, detail, extra, end, english]) => ({
      english: english && terms(english).join(""),
      type, name, path, detail, end, expires: end && Date.parse(end), title: searchKey(name), key: searchKey([name, detail, extra].join(" "))
    }))).catch(err => { index = null; throw err; });
    return index;
  }
  // 日付を絞るリンクに渡すのは、公開データで使う固定の機体名・射場名だけ。
  const flightScopes = new Map([
    ["world", ""], ["jp", "日本"], ["tanegashima", "種子島"], ["kii", "スペースポート紀伊"],
    ["uchinoura", "内之浦"], ["h3", "H3"], ["epsilon", "イプシロン"], ["kairos", "カイロス"],
    ["falcon9", "ファルコン9"], ["spacex", "SpaceX"], ["nasa", "NASA"], ["jaxa", "JAXA"],
    ["rocketlab", "Rocket Lab"], ["electron", "エレクトロン"]
  ]);
  const subjects = new Map([["世界","world"],["日本国内","jp"],["国内","jp"],["日本ノ射場","jp"],
    ["種子島宇宙センター","tanegashima"],["串本","kii"],["内之浦宇宙空間観測所","uchinoura"],
    ["スペースx","spacex"],["スペースエックス","spacex"],["ロケットラボ","rocketlab"]]);
  for (const [scope,name] of flightScopes) {
    subjects.set(norm(name),scope);
    if (scope!=="world" && scope!=="jp") subjects.set(scope,scope);
  }
  function flightLink(words) {
    const q = words.join("");
    const when = q.match(/昨日|本日|今日|明日|明後日/);
    if (!when) {
      const request = q.match(/^(?:次回ノ?|次ノ)?(.*?)ノ?(?:ロケット)?(?:打上|発射)(?:ハ)?(?:予定|時間|日程|情報|イツ|予定日|スケジュール)?[?。]?$/);
      if (!request) return null;
      const key = subjects.get(request[1]);
      if (key === "world" && /次回|次ノ|イツ/.test(q))
        return {path:"/launches/", name:"次の打ち上げを調べる", detail:"日付が発表された世界の予定を日本時間で表示"};
      if (!["spacex","nasa","rocketlab"].includes(key)) return null;
      return {path:"/launches/#scope="+key, name:flightScopes.get(key)+"に関連する打ち上げ",
        detail:"予定と最近の結果から、事業者や搭載物などに名前のある便を抽出"};
    }
    const rest = q.replace(when[0],"").replace(/ロケット(?!ラボ)|打上|発射|予定|日程|時刻|時間|速報|何時|情報|結果/g,"")
      .replace(/^[ノハ]+|[ノハ]+$/g,"");
    const satellite = rest==="人工衛星";
    const key = satellite ? "world" : subjects.get(rest);
    if (!key || !/ロケット|打上|発射/.test(q) && !["falcon9","h3","kairos","epsilon","electron"].includes(key)) return null;
    const offset = {昨日:-1,本日:0,今日:0,明日:1,明後日:2}[when[0]];
    const day = new Date(Date.now() + (9 + 24*offset)*3600000).toISOString().slice(0,10);
    const name = key==="jp" ? "日本の射場" : flightScopes.get(key);
    return {path: key==="world" && !offset ? "/launches/" : "/launches/#day="+day+"&scope="+key,
      name:satellite ? "打ち上げ一覧で搭載物を確認" : (name ? name+"の" : "")+"打ち上げを調べる",
      detail:day.replaceAll("-","/")+"（日本時間）・"+(satellite ? "衛星以外の便も含みます" : "掲載中の予定と結果を確認")};
  }
  // 単独の記録よりも横断して比較できる入口が適する検索。
  const primary={
      "/kigyo/":/宇宙関連企業|宇宙企業|宇宙産業企業|企業一覧|^宇宙会社$/,
      "/industry/jobs/":/求人|採用情報|職種一覧|求人一覧|転職先|就職先/,
      "/industry/materials/":/宇宙機器材料|衛星材料|宇宙用材料|材料選定|材料データベース/,
      "/industry/timeline/":/企業年表|企業別ノ|事業年表|企業研究|年表|時系列/,
      "/industry/deals/":/企業間取引|取引関係|取引事例|取引ト協業|サプライチェーン|供給先|納入先|販売代理店/,
      "/industry/financing/":/上場|資金調達|エクイティ|ipo/,
      "/industry/field/#positioning":/^衛星測位$|測位精度|高精度測位|測位ノ仕組ミ/,
      "/industry/field/#free-imagery":/(?:無料|タダ).*(?:衛星画像|人工衛星写真)|(?:衛星画像|衛星写真).*無料/,
      "/industry/startups/":/宇宙ベンチャー|スタートアップ|jstartup|新興企業/,
      "/industry/sales/":/決算|業績|売上|売上高/,
      "/launches/japan/results/":/打上.*実績|ロケット.*実績|機種別|年別|成否|国内.*結果|打上回数/,
      "/industry/#policy":/政府目標|基本計画|市場目標|成長目標|宇宙政策|倍増|兆円|工程表|試算/,
      "/industry/#market":/市場規模|宇宙市場|衛星産業/,
      "/industry/budget/":/宇宙産業予算|宇宙予算|宇宙関係予算|概算要求|政府予算|予算案|宇宙開発予算/,
      "/industry/data/":/衛星(データ|画像|写真)|入手先|リモートセンシング|衛星観測/,
      "/industry/regions/":/都道府県|地域別|産業集積|地域ノ宇宙産業|全国ノ宇宙企業/,
      "/nyusatsu/":/^(?:jaxa|宇宙)?(?:ノ)?(?:入札|公募|公告|調達|調達情報|入札情報|調達公告|入札公告|公募情報|入札一覧)$/,
      "/launches/":/^(?:世界ノ?)?(?:ロケット)?(?:打上|発射)(?:情報|時刻|時間|予定時間|日程|速報|予定)?$/,
      "/nyusatsu/routes/":/企画競争|技術提案方式|随意契約(?!以外)/,
      "/industry/fund/":/宇宙戦略基金|採択課題|採択一覧/,
      "/industry/":/宇宙ビジネス|宇宙産業マップ|宇宙産業参入|事業参入|業界地図|業界マップ|宇宙産業トハ/,
      "/industry/cases/":/活用|事例|自治体|漏水/,
      "/nyusatsu/calendar/":/イベント|カレンダー|展示会|セミナー/,
      "/nyusatsu/contracts/":/契約金額|契約先|落札|契約実績|受注|入札結果|過去ノ入札|随意契約以外/,
      "/nyusatsu/vendors/":/取引先|取引企業|受注企業|契約先一覧|契約先別|仕入先|受注先/,
      "/nyusatsu/forecast/":/公告予定|入札予定|発注予定|調達予定|発注見通シ/,
      "/kigyo/test/thermal-vacuum/":/tvac|熱真空/,
      "/guide/uchu-shien/":/補助金|支援制度|助成金/,
    "/industry/terms/": /用語集|略語集|宇宙用語|宇宙産業ノ用語/,
    "/industry/updates/": /ニュース|企業発表|プレスリリース/,
    "/industry/#downloads": /csv|ダウンロード|統計データ|データセット/,
    "/industry/cases/#compare": /水道|漏水/,
    "/industry/#navigation": /gnss|qzss|ミチビキ|衛星測位事業/,
    "/industry/#data": /リモセン|リモートセンシング|地球観測/,
    "/industry/#orbit": /スペースデブリ|宇宙ゴミ/
  };
  function priority(row, query) {
    const schedule = /予定|日程|日付|日取リ|次回|イツ|スケジュール|何時|時刻|中継/.test(query);
    const visiting = /見学|チケット|抽選|展望|ツアー|見エル場所|駐車場/.test(query);
    if (row.path==="/kigyo/" && /^(?:(?:日本|国内)ノ?)?宇宙(?:関連|産業)?ノ?(?:企業|会社)(?:一覧)?(?:日本|国内)?$/.test(query)) return 66;
    if (row.path==="/launches/japan/" && /^(?:ロケット)?(?:打上|発射)(?:予定|日程|予定日|情報)?(?:日本|国内|jaxa)$/.test(query)) return 50;
    if (row.path==="/launches/" && primary[row.path].test(query)) return 55;
    if (row.path==="/kengaku/" && /^(?:(?:日本|国内)ノ?)?(?:ロケット)?(?:打上|発射)(?:ノ)?(?:見学|場所|場所ハドコ|見学場所|場|ツアー)$/.test(query)) return 64;
    if (row.path==="/kengaku/kii/" && /^(?:串本|スペースポート紀伊|和歌山)(?:ノ)?(?:ロケット)?(?:打上|発射)$/.test(query)) return 44;
    if (row.type==="企業一覧" && (/企業|メーカー|会社|事業者/.test(query) || /^(?:地上設備|人工衛星)$/.test(query))) return 45;
    if (row.type==="見学" && visiting) return 39;
    if (schedule && !visiting && /^\/launches\/[a-z0-9-]+-f\d+\/$/.test(row.path)) return 40;
    if (row.path==="/launches/japan/" && /^(?:日本|国内|jaxa)ノ?(?:ロケット)?(?:打上|発射)(?:予定|日程|予定日|情報)?$/.test(query)) return 50;
    if (row.path.startsWith("/launches/japan/results/#year-") && /20\d\d/.test(query)) return 37;
    if (primary[row.path]?.test(query)) return 26;
    if (row.type==="打ち上げ" && schedule) return 19;
    if (row.type==="見学" && /ロケット|打チ上ゲ|打上ゲ/.test(query) && !/企業|経済|産業|事例/.test(query)) return 9;
    if (row.type==="試験設備" && !row.path.includes("#") && /料金|費用|価格|設備|施設|試験場/.test(query)) return 18;
    if (row.type==="日程" && /商談会|マッチング|申込|締切/.test(query)) return 17;
    if (row.type==="決算" && /補助金|受注残|営業損益|決算|利益|赤字/.test(query)) return 13;
    if (row.type==="活用事例" && /事例|導入実績|導入先/.test(query)) return 16;
    if (row.type==="仕事の疑問" && row.path.includes("#")) return query.length>=6 ? 5 : 0;
    if (row.type==="用語") {
      if (row.path.includes("#compare-")) return /違イ|比較/.test(query) ? 40 : -4;
      if (row.path.includes("#") && /トハ|ッテ何|何ノ略|ノ意味|ノ略|違イ/.test(query)) return 38;
      return row.title.flat.startsWith(query) ? 6 : -4;
    }
    if (row.type==="地球観測衛星" && /機数|何機|稼働|運用|衛星数|打上数/.test(query)) return 21;
    if (row.type==="観測データ" && /海面水温|夜間光|地盤沈下|植生指数|降水量/.test(query)) return 18;
    if (row.type==="採択課題" && /採択/.test(query)) return 12;
    if (row.type==="取引と協業" && row.path.includes("#by-") && /取引先|納入先|発注先|顧客|協力会社|仕入先/.test(query)) return 34;
    if (row.type==="企業" && /企業|会社/.test(query)) return 6;
    if (row.type==="製品" && /製品|部品/.test(query)) return 5;
    if (row.type==="過去の契約") return /受注|落札|契約/.test(query) ? 11 : -5;
    if (row.type==="公告予定" && !/予定/.test(query)) return -3;
    if (row.type==="日程" && /イベント|展示会|セミナー/.test(query)) return 6;
    if (row.type==="公募" && row.end) return 3;
    return 0;
  }
  // 複合語は、意味を変えずに区切れるものだけを対象にする。型番や社名内の「ノ」は維持。
  function compound(word) {
    // 「H3ロケット打ち上げ予定」と「H3 ロケット 打ち上げ 予定」は同じ条件。
    const place = word.match(/^(.+?)(?:ロケット)?発射場$/);
    if (place) return [place[1],"発射場"];
    const launch = word.match(/^(.*?)(ロケット)?(?:打上|発射)(予定日|予定時間|予定|日程|時間|時刻|情報|場所|見学場所|見学|中継|実績|結果|速報|スケジュール|今日|明日)?$/);
    if (launch) return [launch[1].replace(/^(日本|国内)ノ$/, "$1"),launch[2],"打上",launch[3]].filter(Boolean);
    const parts = word.match(/^(世界|国内|日本|国|宇宙企業|宇宙産業|宇宙開発|宇宙政策|宇宙戦略基金|jaxa)ノ?(宇宙市場|宇宙企業|宇宙予算|市場規模|売上高|決算|ニュース|予算|入札結果|調達予定|採択一覧|採択企業|契約金額|入札|公告|調達|公募|採択|補助金)(推移)?$/);
    if (!parts) return [word];
    // 「国の宇宙予算」は国名の条件に当たらない。
    return [parts[1] === "国" ? "" : parts[1], parts[2], parts[3]].filter(Boolean);
  }
  function groupLinks(rows, words, includeVariants = expand) {
    const types = new Map(), query = words.join(""), at = Date.now();
    const company = query.replace(/^(株式会社|合同会社|有限会社)|(株式会社|合同会社|有限会社)$/g, "");
    const filters = includeVariants ? words.flatMap(compound) : words;
    const gloss = filters.map(t=>t.replace(/(?:トハ何ノ略|ハ何ノ略|トハ|ノ意味|ッテ何|ノ略)[?。]?$/,"")).filter(Boolean);
    for (const row of rows) {
      if (row.expires && row.expires <= at) continue;
      const legal = row.type === "企業" && company && (row.title.flat === company || row.english === company);
      const searchTerms = includeVariants && row.path==="/nyusatsu/contracts/" && filters.includes("随意契約以外")
        ? filters.map(w=>w==="随意契約以外" ? "競争入札" : w) : filters;
      if (!legal && !match(row.key, searchTerms, includeVariants)
          && !(row.type==="用語" && gloss.length && match(row.key,gloss,false))) continue;
      const exact = legal || row.title.flat === query;
      const alias = includeVariants && words.length === 1 && normalizedVariants.get(words[0])?.includes(row.title.flat);
      const score = (exact ? 60 : alias ? 50 : 0) + filters.reduce((n,w) =>
        n + (contains(row.title, w) ? 8 : includeVariants && match(row.title, [w]) ? 6 : 0), 0) +
        (row.type === "企業" && (exact || alias) ? 10 : 0) +
        priority(row,query);
      if (!types.has(row.type)) types.set(row.type, []);
      types.get(row.type).push({...row, score});
    }
    for (const arr of types.values()) arr.sort((a, b) => b.score - a.score);
    return Array.from(types).sort((a, b) => b[1][0].score - a[1][0].score);
  }
  // 文章がそのままでは一致しないときだけ、文中の語をすべて含む関連候補を探す。
  // 入力を置き換えたり、型番の数字を落としたり、保存検索の条件を緩めたりしない。
  let segmenter;
  function relatedFor(rows,raw) {
    const none = {labels:[],sections:[]};
    const text = raw.normalize("NFKC").trim();
    if (text.length<5 || text.length>120 || !/[ぁ-ゖ]/.test(text) ||
        !/(?:[?。]|です|ます|たい|とは|には|から|できる|教えて|知りたい|探して|ほしい|[しえっい]て(?:いる|る)|向け|何(?:機|社|件)|の[一-龯ァ-ヶ])/u.test(text)) return none;
    const preserved = /^(?:きぼう|みちびき|はやぶさ|ひまわり|だいち|しずく|いぶき|かぐや|あかつき|ひので|あらせ|はくと|こうのとり|ものづくり)$/;
    // 用言の一部分だけが「受」「調」などの独立した検索語になるのを避ける。
    if (/以外|を除(?:い|く)|に限らず|を含ま(?:ず|ない)|ではない|使えない|できない|ていない|てない|ていません/.test(text)) return none;
    // 「自治体向け」などは対象を示す名詞を残す。数を尋ねる表現は「機数」等に揃える。
    const query=text.replace(/([\p{Script=Han}\p{Script=Katakana}ー])向け(?=$|[のにで\p{Script=Han}\p{Script=Katakana}\s])/gu,"$1 ")
      .replace(/(?:今|現在)?何(機|社|件)(?=$|[がをでかあ動し?。\s])/gu," $1数 ")
      .replace(/動いて(?:いる|る)/g," 稼働 ")
      .replace(/変わ(?:る|った|りま|って)/g," 変更 ")
      .replace(/(?:取り)?扱っ?て(?:いる|る)/g," 取扱 ")
      .replace(/沈(?:んで|み|む)/g," 沈下 ")
      .replace(/大きく(?:する|したい|な[るっ])/g," 拡大 ")
      .replace(/(?:活|生)か(?:し|せ|す)|(?:に関|に対)(?:する|して|した)|(?:を|に|で)使(?:う|い|っ|え|わ)/g," ")
      .replace(/(?:使え|受け|調べ|始め|出て|就け|少し|終わ|終え|動き|取りたい|探し|知りた|教え|考え|まとめて|思っ)/g," ");
    const useful = w => preserved.test(w) || (/[\p{Script=Han}\p{Script=Katakana}A-Za-z0-9]/u.test(w)
      && !/^(?:何|今|所|時|事|方|者|物|知|知る|教|教え|探|探す|探し|調べ|調べる|見|見る|見つけ|聞|分か|分かる|思|始|始め|始める|取|取る|出来|欲し|必要な)$/u.test(w));
    function attempt(chunks) {
      const labels=[...new Set(chunks.filter(useful))];
      const keys=[...new Set(labels.flatMap(terms))];
      if (keys.length<2 || keys.length>12 || keys.join("").length<3) return none;
      const sections=groupLinks(rows,keys,true);
      return sections.length ? {labels,sections} : none;
    }
    // ひらがなを含む固有名詞と英数字の型番を保ち、まず複合語のまま照合する。
    // 「はんだ付け」を「付」、「申し込み先」を「申」「込」「先」に切らない。
    const phrases=/打ち?上げ|見積も?り|相乗り|申(?:し)?込(?:み)?(?:先|方法|期限)?|問(?:い)?合(?:わ)?せ(?:先)?|取(?:り)?引き?先|仕入れ?先|(?:はんだ|ハンダ|半田)付け?|ものづくり|太陽電池パネル|(?:19|20)\d{2}年度?/g;
    const chunks=query.replace(phrases," $& ").split(/\s+/).flatMap(part=>{
      if (preserved.test(part)) return [part];
      if (part && part.match(phrases)?.[0]===part) return [part];
      return part.match(/きぼう|みちびき|はやぶさ|ひまわり|だいち|しずく|いぶき|かぐや|あかつき|ひので|あらせ|はくと|こうのとり|[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*|[\p{Script=Han}\p{Script=Katakana}ー々]+/gu)||[];
    });
    const result=attempt(chunks);
    if (result.sections.length || typeof Intl.Segmenter !== "function" || /[A-Za-z0-9][.-][A-Za-z0-9]/.test(text)) return result;
    segmenter ||= new Intl.Segmenter("ja",{granularity:"word"});
    const split=chunks.flatMap(t=>/[ぁ-ゖA-Za-z0-9]/.test(t) ? [t] : Array.from(segmenter.segment(t),x=>x.segment));
    return split.length===chunks.length ? none : attempt(split);
  }
  async function search() {
    const now = ++generation, words = terms(input.value);
    results.hidden = false;
    list.replaceChildren();
    if (!words.length) {
      window.UchuWatch?.saved(list);
      report.textContent = list.children.length ? "保存した検索とキーワード" : "よく使うキーワード";
      const links = el("div", "", "term-links");
      for (const term of ["市場規模", "宇宙戦略基金", "衛星データ 活用事例", "JAXA 公募", "熱真空試験", "五軸加工", "H3", "福岡"]) {
        const b = el("button", term, "chip");
        b.type = "button";
        b.addEventListener("click", () => showSearch(term));
        links.append(b);
      }
      list.append(links);
      return;
    }
    const flights = expand && !additions && flightLink(words);
    if (flights) {
      // 一覧を開くための操作。予定が存在するかは一覧側で判定し、検索件数には含めない。
      report.textContent = flights.path.includes("#day=") ? "日付を指定して一覧を開けます" : "打ち上げ一覧を開けます";
      const section = el("section"), link = el("a","","search-hit");
      link.href = flights.path;
      link.append(el("strong",flights.name),el("span",flights.detail));
      link.addEventListener("click", () => {
        hideSearch();
        if (link.hash && location.pathname===link.pathname && location.hash===link.hash)
          window.dispatchEvent(new Event("hashchange"));
      });
      section.append(el("h3","打ち上げの日程"),link);
      list.append(section);
      return;
    }
    report.textContent = "検索中…";
    let rows;
    try { rows = await loadIndex(); }
    catch {
      if (now === generation) report.textContent = "読み込めませんでした。下の一覧からも探せます。";
      return;
    }
    if (now !== generation) return;
    const allSections = groupLinks(rows, words);
    const related=!allSections.length && expand && !additions ? relatedFor(rows,input.value) : null;
    const fallback=!!related?.sections.length;
    const selection = fallback ? null : window.UchuWatch?.controls(list,input.value.trim(),expand,allSections,additions);
    const sections = fallback ? related.sections : selection || allSections;
    const count = sections.reduce((n, [, entries]) => n + entries.length, 0);
    report.textContent = fallback ? "関連候補 "+count+"件" :
      count ? count + "件見つかりました" : "該当する情報がありません";
    if (fallback) {
      const phrase=related.labels.join(" ");
      const note=el("div","","search-related");
      note.append(el("p","入力文のままでは0件です。次の語をすべて含む候補を表示しています。別表記も含みます。"));
      const use=el("button",phrase+" で検索","reset-link");
      use.type="button";
      use.dataset.refine="";
      use.addEventListener("click",()=>showSearch(phrase));
      const exact=el("button","入力文だけで探す","reset-link");
      exact.type="button";
      exact.addEventListener("click",()=>showSearch(input.value,false));
      note.append(use,exact);
      list.append(note);
    }
    const alternatives = [...new Set(words.flatMap(w => variants.get(w) || []))];
    if (!fallback && alternatives.length) {
      const line = el("div", "", "search-variants");
      const change = el("button", expand ? "入力語だけで探す" : "別表記も含める", "reset-link");
      change.type = "button";
      change.addEventListener("click", () => {
        expand = !expand; additions = false;
        group = "";
        input.focus({preventScroll:true});
        search();
      });
      line.append(el("span", expand ? alternatives.join("・") + " も検索" : "別表記を除外中"), change);
      list.append(line);
    }
    if (!count) {
      if (selection) { report.textContent="新しく該当した項目はありません"; return; }
      list.append(el("p", "単語を減らすか、会社名や製品名の一部で検索してみてください。", "no-search"));
      return;
    }
    const selectGroup = (value) => {
      group = value;
      search().then(() => { input.focus({preventScroll: true}); });
    };
    if (group) {
      const back = el("button", "← 検索結果に戻る", "reset-link");
      back.addEventListener("click", () => selectGroup(""));
      list.append(back);
    }
    for (const [type, entries] of sections) {
      if (group && group !== type) continue;
      const section = el("section"), label = el("h3", type + "　" + entries.length + "件");
      section.append(label);
      const single = group || sections.length===1;
      const renderItem = item => {
        const link = el("a", "", "search-hit");
        link.href = item.path;
        link.append(el("strong", item.name), el("span", item.detail));
        link.addEventListener("click", () => {
          track("portal_result", {content_type: type});
          hideSearch();
          if (location.pathname === link.pathname && link.hash === location.hash && link.hash)
            window.dispatchEvent(new Event("hashchange"));
        });
        const pair=el("div","","hit-pair");
        pair.append(link);
        window.UchuPins?.addButton(pair,item.path,item.name,true);
        section.append(pair);
        return link;
      };
      // 分野別の一覧と目的別の解説が両方あるときは、別の入口も最初の3件で見せる。
      const nextTop = sections[1]?.[1][0]?.score;
      const cross = type===sections[0][0] && nextTop>=26 && nextTop>entries[2]?.score;
      let offset = single ? 30 : cross ? 2 : 3;
      entries.slice(0,offset).forEach(renderItem);
      if (single && entries.length > offset) {
        const next = el("button","","reset-link");
        next.type = "button";
        function appendNext() {
          next.textContent = "次の" + Math.min(30,entries.length-offset) + "件を見る ↓";
          section.append(next);
        }
        next.addEventListener("click",()=>{
          next.remove();
          const shown = entries.slice(offset,offset+30).map(renderItem);
          offset+=shown.length;
          if (entries.length>offset) appendNext();
          shown[0]?.focus();
        });
        appendNext();
      } else if (!single && entries.length > offset) {
        const more = el("button", type + " " + entries.length + "件に絞る →", "reset-link");
        more.addEventListener("click", () => selectGroup(type));
        section.append(more);
      }
      list.append(section);
    }
    list.scrollTop = 0;
  }
  let calling = false;
  function showSearch(term, useAliases=true, onlyAdditions=false) {
    calling = true;
    const mobileNav = nav.classList.contains("open");
    if (mobileNav) menu(false, true);
    if (sheet && !sheet.open) {
      sheet._returnTo = document.activeElement;
      sheet.showModal();
    }
    if (typeof term === "string") { input.value = term; expand = useAliases; additions = onlyAdditions; }
    input.focus({preventScroll: !!sheet});
    calling = false;
    if (!sheet) root.scrollIntoView({block: "nearest"});
    group = "";
    search();
  }
  all("[data-search-open]").forEach(b => b.addEventListener("click", () => showSearch()));
  all("[data-term]").forEach(b => b.addEventListener("click", () => showSearch(b.dataset.term)));
  input.addEventListener("input", () => { expand = true; additions = false; group = ""; search(); });
  input.addEventListener("focus", () => { if (!calling && results.hidden && input.value) search(); });
  input.addEventListener("click", () => { if (results.hidden) search(); });
  one("[data-submit-search]").addEventListener("click", () => showSearch());
  one("[data-dismiss-search]").addEventListener("click", () => { if (!sheet) input.focus(); hideSearch(); });
  root.addEventListener("keydown", async e => {
    if (e.isComposing) return;
    if (e.target === input && e.key === "Enter") {
      e.preventDefault();
      if (results.hidden) await search();
      one(".search-hit", list)?.focus();
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    e.preventDefault();
    if (results.hidden) await search();
    const hits = [input, ...all(".search-hit", list)];
    const i = hits.indexOf(document.activeElement);
    hits[(i + hits.length + (e.key === "ArrowDown" ? 1 : -1)) % hits.length].focus();
  });
  document.addEventListener("keydown", e => {
    if (e.isComposing) return;
    if (e.key === "Escape") {
      if (nav.classList.contains("open")) menu(false, true);
      else if (!sheet && !results.hidden) { input.focus(); hideSearch(); }
    }
    if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !one("dialog[open]") &&
        !e.target.closest("input,select,textarea,[contenteditable=true]")) {
      e.preventDefault(); showSearch();
    }
  });
  if (!sheet) {
    document.addEventListener("pointerdown", e => { if (!root.contains(e.target)) hideSearch(); });
    document.addEventListener("focusin", e => { if (!root.contains(e.target)) hideSearch(); });
  }
  const calendar = one("[data-date-preview]");
  if (calendar) {
    const refreshDates = () => {
      let count = 0;
      const at = Date.now();
      all("[data-close-at]",calendar).forEach(a => {
        a.hidden = Date.parse(a.dataset.closeAt) <= at || ++count > 3;
      });
      one("[data-no-dates]",calendar).hidden = count > 0;
    };
    refreshDates();
    setInterval(refreshDates, 30000);
    window.addEventListener("pageshow",refreshDates);
  }
  window.Uchu = {one, all, el, norm, searchKey, terms, match, showSearch, track, loadIndex, groupLinks, menu, hideSearch, flightScopes};
})();
