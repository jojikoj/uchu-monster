/* 絞り込みは検索条件を残さず端末内で行う。元のカードは全社分HTMLにある。 */
(() => {
  "use strict";
  const {one, all, el, terms, norm, match, showSearch, track} = Uchu;
  const root = one("[data-company-filter]");
  if (!root) return;
  const productMode = root.hasAttribute("data-products"), maximum = productMode ? 4 : 3;
  const unit = productMode ? "件" : "社", event = productMode ? "product_" : "company_";
  const diff = one("[data-diff]"), shared = one("[data-share-url]"), status = one("[data-share-status]");
  const query = one("[data-cf-q]"), region = one("[data-cf-area]"), route = one("[data-cf-route]");
  const category = one("[data-category]");
  const chips = all("[data-cf-cat]"), more = one("[data-cf-more]"), showAll = one("[data-cf-all]");
  const info = one("[data-cf-result]"), empty = one("[data-cf-empty]");
  const chosen = new Map(), bar = one("[data-compare-bar]"), sheet = one(".compare-sheet");
  const text = (parent, selector) => one(selector, parent)?.textContent.trim() || "";
  const href = (parent, selector) => one(selector, parent)?.href || "";
  const cards = all(".company-card", root).map(card => {
    const name = text(card, ".company-name"), english = text(card, ".company-en");
    const pick = one("[data-choose]", card);
    if (productMode) {
      const specs = new Map(all(".product-specs dt", card).map(dt => [dt.textContent, dt.nextElementSibling.textContent]));
      const key = norm([name, card.dataset.en, text(card, ".product-brand"), text(card, ".product-group"),
        card.dataset.route, text(card, "[data-usage]"), ...Array.from(specs).flat(), text(card, ".product-note"), "宇宙 部品"].join(" "));
      return {card, key, name, specs, pick};
    }
    const area = text(card, ".office span"), products = all(".company-products li", card).map(i => i.textContent);
    const note = text(card, ".company-what"), contact = text(card, ".contact-line a");
    const fields = all(".card-meta .pill", card).map(i => i.textContent);
    const models = all(".related-products a", card).map(a => a.textContent);
    const key = norm([name, english, area, ...fields, ...products, ...models, note, contact, card.dataset.type, text(card, ".contact-line span")].join(" "));
    return {card, key, name, area, products, fields, note, contact, pick};
  });
  let cat = "", limit = 12, lastCount = 0;

  function render() {
    const words = terms(query.value);
    const hits = cards.filter(({card, key}) => {
      const data = card.dataset;
      return (!cat || data.cat.split(" ").includes(cat)) &&
        (!region.value || data.area.split(" ").includes(region.value)) &&
        (!route.value || data.route.split(" ").includes(route.value)) && match(key, words);
    });
    const seen = hits.slice(0, limit), visible = new Set(seen);
    for (const item of cards) item.card.hidden = !visible.has(item);
    for (const chip of chips) chip.setAttribute("aria-pressed", String(cat === chip.dataset.cfCat));
    if (category) category.value = cat;
    info.textContent = hits.length + unit + (hits.length > limit ? "中 " + limit + unit + "を表示" : "を表示");
    empty.hidden = hits.length !== 0;
    more.hidden = showAll.hidden = hits.length <= limit;
    more.textContent = "次の" + Math.min(12, Math.max(0, hits.length - limit)) + unit + "を表示";
    lastCount = hits.length;
    return hits;
  }
  function refilter() { limit = 12; render(); }
  function reset() { query.value = region.value = route.value = cat = ""; limit = 12; }
  query.addEventListener("input", refilter);
  [region, route].forEach(s => s.addEventListener("change", refilter));
  category?.addEventListener("change", () => { cat = category.value; refilter(); });
  chips.forEach(chip => chip.addEventListener("click", () => {
    cat = chip.dataset.cfCat;
    refilter();
  }));
  all("[data-cf-reset]").forEach(b => b.addEventListener("click", () => { reset(); render(); query.focus(); }));
  one("[data-cf-search]").addEventListener("click", () => showSearch(query.value || region.value));
  for (const b of [more, showAll]) b.addEventListener("click", () => {
    const start = limit;
    limit = b === showAll ? cards.length : limit + 12;
    const next = render()[start];
    if (next) {
      next.card.focus({preventScroll: true});
      next.card.scrollIntoView({block:"start"});
    }
  });
  let bounced = false;
  query.addEventListener("change", () => {
    if (query.value.trim()) track(event + "filter", {has_results: lastCount ? "yes" : "no"});
  });
  function reveal() {
    const id = location.hash.slice(1);
    const item = cards.find(c => c.card.id === id);
    if (id.startsWith("compare=")) {
      render();
      openExample(id.slice(8).split("+"), query);
    } else if (!productMode && id === "proposals") {
      reset(); route.value = "offer"; render();
    } else if (item) {
      if (item.card.hidden || !bounced) {
        reset();
        limit = Math.max(12, (1 + Math.floor(cards.indexOf(item) / 12)) * 12);
        render();
      }
      requestAnimationFrame(() => {
        item.card.scrollIntoView({block:"center", behavior:"instant"});
        item.card.focus({preventScroll:true});
      });
    } else render();
    bounced = true;
  }


  function setPicked() {
    const count = chosen.size;
    for (const c of cards) {
      const selected = chosen.has(c.card.id);
      c.pick.setAttribute("aria-pressed", String(selected));
      c.pick.textContent = selected ? "✓ 選択中" : "＋ 比較";
      c.pick.disabled = !selected && count >= maximum;
      c.card.classList.toggle("picked", selected);
    }
    bar.hidden = count === 0;
    one("[data-compare-count]").textContent = count + unit + "を選択" + (count === maximum ? "（上限）" : "");
    one("[data-compare-names]").textContent = [...chosen.values()].map(c => c.name).join("、");
    document.body.classList.toggle("has-picked", count > 0);
  }
  for (const c of cards) c.pick.addEventListener("click", () => {
    if (!chosen.delete(c.card.id) && chosen.size < maximum) chosen.set(c.card.id, c);
    setPicked();
  });
  function details(item) {
    const {card, name, fields, area, products, note, contact} = item;
    const sources = all(".company-sources a", card);
    return [
      ["企業", name, href(card, ".company-name a")],
      ["所在地", area || "未確認", href(card, ".office")],
      ["分野", fields.join("、")],
      ["製品・工程", products.join("、")],
      ["主な実績", note],
      ["掲載事例", all(".related-products a", card).map(a => a.textContent.replace(/ →$/, "")).join("、") || "—"],
      ["窓口", contact || "掲載なし", href(card, ".contact-line a")],
      ["窓口の対象", text(card, ".contact-line span") || "公式サイトで確認"],
      ["公式サイト", "サイトを開く ↗", href(card, ".company-links > a")],
      ["事業の根拠", sources.length ? sources[0].textContent : "公式サイト", sources[0]?.href || href(card, ".company-links > a")],
      ["事業の確認日", card.dataset.checked]
    ];
  }
  function records() {
    const selected = [...chosen.values()];
    if (!productMode) return selected.map(details);
    const specNames = [...new Set(selected.flatMap(c => Array.from(c.specs.keys())))];
    const hasAlt = selected.some(c => href(c.card, "[data-alt]"));
    const hasNote = selected.some(c => text(c.card, ".product-note"));
    return selected.map(({card, name, specs}) => [
      ["製品・事例", name, href(card, ".company-name a")],
      ["企業", text(card, "[data-brand]"), href(card, "[data-brand]")],
      ["区分", card.dataset.route],
      ["用途", text(card, "[data-usage]")],
      ...specNames.map(k => [k, specs.get(k) || "—"]),
      ...(hasNote ? [["補足", text(card, ".product-note") || "—"]] : []),
      ["確認事項", text(card, "[data-ask]")],
      ["公式資料", "資料を開く ↗", href(card, "[data-evidence]")],
      ...(hasAlt ? [["関連資料", text(card, "[data-alt]") || "—", href(card, "[data-alt]")]] : []),
      ["窓口", text(card, "[data-contact]") || "掲載なし", href(card, "[data-contact]")],
      ["確認日", card.dataset.checked]
    ]);
  }
  // 文面はページ内で製品ごとに分け、比較リンクや解析イベントには残さない。
  function prepareInquiry() {
    const panel = one("#inquiry"), toggle = one("[data-rfq-toggle]");
    const select = one("[data-rfq-choice]"), draft = one("[data-rfq-message]");
    const note = one("[data-rfq-status]"), drafts = new Map();
    const link = one("[data-rfq-contact]"), save = one("[data-rfq-save]"), copy = one("[data-rfq-copy]");
    function model({name,card}) {
      const brand = text(card, "[data-brand]");
      const production = card.dataset.route === "製品";
      const ask = production ? "現在の供給可否と、該当する仕様書の版をお知らせいただけますか。" :
        "公開事例を拝見しました。類似の用途について、新規のご相談が可能か教えていただけますか。";
      return [
        "件名　" + name + "についてのご相談",
        "", brand + "　ご担当者様", "", "［会社名・部署・氏名］と申します。",
        "下記の条件で" + (production ? "製品の採用" : "製作・技術相談") + "を検討しています。",
        ask, "",
        (production ? "対象製品　" : "参考事例　") + name,
        "参照資料　" + href(card, "[data-evidence]"),
        "用途・使用環境　［例　地上での評価、温度範囲］",
        "数量　［試作・評価用と量産分を区別］",
        "希望納期　［時期］",
        "確認したいこと　" + text(card, "[data-ask]"),
        "", "ご対応が可能でしたら、概算費用と納期、提出可能な検査記録、見積りに必要な追加情報をお知らせください。",
        "よろしくお願いいたします。"
      ].join("\n");
    }
    function controls() { save.disabled = copy.disabled = !draft.value.trim(); }
    function loadDraft() {
      const item = chosen.get(select.value);
      if (!item) return;
      draft.value = drafts.get(select.value) ?? model(item);
      draft.scrollTop = 0;
      note.textContent = "";
      controls();
      const url = href(item.card, "[data-contact]");
      link.href = url || href(item.card, "[data-brand]");
      link.textContent = text(item.card, "[data-brand]") + (url ? "の窓口を開く ↗" : "の企業情報を開く ↗");
    }
    function refresh() {
      const last = select.value;
      select.replaceChildren();
      for (const [id,item] of chosen) {
        const option = el("option", item.name + " ｜ " + text(item.card, "[data-brand]"));
        option.value = id;
        select.append(option);
      }
      if (chosen.has(last)) select.value = last;
      if (panel.hidden) return;
      loadDraft();
    }
    function show(on) {
      panel.hidden = !on;
      sheet.scrollTop = 0;
      toggle.textContent = on ? "下書きを閉じる" : "問い合わせ文を作る";
      toggle.setAttribute("aria-expanded", String(on));
      if (on) {
        refresh(); select.focus({preventScroll: true});
        const body = one(".sheet-body", sheet);
        body.scrollTop += panel.getBoundingClientRect().top - body.getBoundingClientRect().top - 10;
        track("product_inquiry_open");
      }
    }
    select.addEventListener("change", loadDraft);
    toggle.addEventListener("click", () => show(panel.hidden));
    one("[data-rfq-start]").addEventListener("click", () => show(true));
    one("[data-rfq-back]").addEventListener("click", () => { show(false); toggle.focus(); one(".sheet-body", sheet).scrollTop = 0; });
    sheet.addEventListener("close", () => show(false));
    draft.addEventListener("input", () => {
      drafts.set(select.value, draft.value);
      note.textContent = "";
      controls();
    });
    one("[data-rfq-reset]").addEventListener("click", () => {
      if (drafts.has(select.value) && !confirm("選択中の文面だけを初期化しますか？")) return;
      drafts.delete(select.value);
      loadDraft();
    });
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(draft.value); note.textContent = "コピーしました。"; }
      catch { draft.focus(); draft.select(); note.textContent = "選択した文面をコピーしてください。"; }
    });
    save.addEventListener("click", () => {
      const link = el("a");
      link.href = URL.createObjectURL(new Blob(["\ufeff", draft.value], {type:"text/plain;charset=utf-8"}));
      link.download = "uchu-" + select.value + ".txt";
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      note.textContent = "保存用ファイルを作成しました。";
    });
    return refresh;
  }
  const updateInquiry = productMode ? prepareInquiry() : () => {};
  function comparison() {
    updateInquiry();
    status.textContent = "";
    shared.hidden = true;
    diff.disabled = chosen.size <= 1;
    if (diff.disabled) diff.checked = false;
    const table = el("table", "", "compare-table"), data = records();
    table.dataset.count = data.length;
    table.append(el("caption", "選択した" + data.length + unit + "の比較", "visually-hidden"));
    const head = table.createTHead(), body = table.createTBody();
    data[0].forEach(([title], n) => {
      if (n && diff.checked && data.every(c => c[n][1] === data[0][n][1] && c[n][2] === data[0][n][2])) return;
      const row = (n ? body : head).insertRow();
      const label = el("th", title);
      label.scope = n ? "row" : "col";
      row.append(label);
      for (const [i, company] of data.entries()) {
        const [, value, url] = company[n];
        const cell = el(n ? "td" : "th");
        if (!n) cell.scope = "col";
        if (url && n) {
          const a = el("a", value);
          a.href = url;
          cell.append(a);
        } else cell.textContent = value;
        if (!n) {
          const b = el("button", "外す", "reset-link"), selected = [...chosen.values()][i];
          b.type = "button";
          b.setAttribute("aria-label", selected.name + "を比較から外す");
          b.addEventListener("click", () => {
            chosen.delete(selected.card.id);
            setPicked();
            if (!chosen.size) { sheet.close(); selected.pick.focus(); }
            else { comparison(); one("[data-close]", sheet).focus(); }
          });
          cell.append(b);
        }
        row.append(cell);
      }
    });
    const wrapper = one("[data-compare-table]");
    wrapper.replaceChildren(table);
    wrapper.scrollTop = wrapper.scrollLeft = 0;
  }
  let previous = null;
  function showCompare(trigger) {
    diff.checked = false;
    comparison();
    sheet._returnTo = trigger;
    sheet.showModal();
    one(".sheet-body", sheet).scrollTop = 0;
    track(event + "compare", {items_count: chosen.size});
  }
  function openExample(ids, trigger) {
    if (sheet.open || !ids.length || ids.length > maximum || new Set(ids).size !== ids.length) return;
    const entries = ids.map(id => cards.find(x => x.card.id === id));
    if (entries.some(x => !x)) return;
    if (chosen.size) previous = new Map(chosen);
    chosen.clear();
    for (const item of entries) chosen.set(item.card.id, item);
    setPicked();
    showCompare(trigger);
  }
  sheet.addEventListener("close", () => {
    if (previous) {
      chosen.clear();
      previous.forEach((value, key) => chosen.set(key, value));
      previous = null;
      setPicked();
    }
    if (location.hash.startsWith("#compare=")) history.replaceState(history.state, "", location.pathname + location.search);
  });
  all("[data-example]").forEach(button => button.addEventListener("click", () =>
    openExample(button.dataset.example.split(" "), button)));
  one("[data-open-pair]")?.addEventListener("click", e =>
    openExample(one("[data-pair]").value.split(" "), e.currentTarget));
  diff.addEventListener("change", comparison);
  one("[data-share]").addEventListener("click", async () => {
    const url = location.origin + location.pathname + "#compare=" + [...chosen.keys()].join("+");
    try {
      await navigator.clipboard.writeText(url);
      status.textContent = "コピーしました";
    } catch {
      status.textContent = "下のリンクをコピーしてください";
      shared.hidden = false;
      shared.value = url;
      shared.select();
    }
  });
  one("[data-compare-show]").addEventListener("click", e => showCompare(e.currentTarget));
  one("[data-compare-clear]").addEventListener("click", () => {
    const active = cards.find(c => !c.card.hidden && chosen.has(c.card.id));
    chosen.clear(); setPicked();
    (active?.pick || query).focus({preventScroll: !!active});
  });
  one("[data-compare-csv]").addEventListener("click", () => {
    const rows = records().map((fields, i) => {
      const item = [...chosen.values()][i];
      const record = {};
      for (const [label, value, url] of fields) {
        if (label !== "公式サイト") record[label] = value;
        if (url) record[label + " URL"] = url;
      }
      if (!productMode) record["事業の出典一覧"] = all(".company-sources a", item.card).map(a => a.href).join(" ");
      return record;
    });
    const keys = [...new Set(rows.flatMap(row => Object.keys(row)))];
    const quote = v => '"' + String(v ?? "").replace(/^\s*[=+\-@]/, s => "'" + s).replace(/"/g, '""') + '"';
    const csv = [keys, ...rows.map(r => keys.map(k => r[k]))].map(line => line.map(quote).join(",")).join("\r\n");
    const a = el("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + csv + "\r\n"], {type:"text/csv;charset=utf-8"}));
    a.download = productMode ? "uchu-products.csv" : "uchu-companies.csv";
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    track(event + "export", {items_count: chosen.size});
  });
  window.addEventListener("hashchange", reveal);
  reveal();
})();
