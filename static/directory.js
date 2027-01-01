/* 絞り込みは検索条件を残さず端末内で行う。元のカードは全社分HTMLにある。 */
(() => {
  "use strict";
  const {one, all, el, terms, searchKey, match, showSearch, track} = Uchu;
  const root = one("[data-company-filter]");
  if (!root) return;
  const productMode = root.hasAttribute("data-products"), maximum = productMode ? 4 : 3;
  const lab = root.hasAttribute("data-labs") ? Uchu.labs : null;
  const hasInquiry = productMode || !!lab;
  const unit = hasInquiry ? "件" : "社", event = lab ? "lab_" : productMode ? "product_" : "company_";
  const diff = one("[data-diff]"), shared = one("[data-share-url]"), status = one("[data-share-status]");
  const query = one("[data-cf-q]"), region = one("[data-cf-area]"), route = one("[data-cf-route]");
  const category = one("[data-category]");
  const chips = all("[data-cf-cat]"), more = one("[data-cf-more]"), showAll = one("[data-cf-all]");
  const info = one("[data-cf-result]"), live = one("[data-cf-status]"), empty = one("[data-cf-empty]");
  const chosen = new Map(), bar = one("[data-compare-bar]"), sheet = one(".compare-sheet");
  const text = (parent, selector) => one(selector, parent)?.textContent.trim() || "";
  const href = (parent, selector) => one(selector, parent)?.href || "";
  const cards = all(".company-card", root).map(card => {
    const name = text(card, ".company-name"), english = text(card, ".company-en");
    const pick = one("[data-choose]", card);
    if (lab) return lab.item(card, name, pick);
    if (productMode) {
      const specs = new Map(all(".product-specs dt", card).map(dt => [dt.textContent, dt.nextElementSibling.textContent]));
      const key = searchKey([name, card.dataset.en, card.dataset.alias, text(card, ".product-brand"), text(card, ".product-group"),
        card.dataset.route, text(card, "[data-usage]"), ...Array.from(specs).flat(), text(card, ".product-note"), "宇宙 部品"].join(" "));
      return {card, key, name, specs, pick};
    }
    const area = text(card, ".office span"), products = all(".company-products li", card).map(i => i.textContent);
    const note = text(card, ".company-what"), contact = text(card, ".contact-line a");
    const fields = all(".card-meta .pill", card).map(i => i.textContent);
    const models = all(".related-products a", card).map(a => a.textContent);
    const key = searchKey([name, english, card.dataset.alias, card.dataset.background, area, text(card, ".buyer-needs a"), ...fields, ...products, ...models, note, contact, card.dataset.type, text(card, ".contact-line span")].join(" "));
    return {card, key, name, area, products, fields, note, contact, pick};
  });
  const proofs=all("[data-has]",root);
  let cat = "", limit = 12, lastCount = 0;
  const list = one(".company-grid", root);
  const brief = el("button", "一覧表示", "brief-toggle js-only");
  brief.type = "button";
  brief.setAttribute("aria-pressed","false");
  brief.setAttribute("aria-label","一覧表示に切り替える");
  info.after(brief);
  let compact = false, assembled = false;
  function showDetails(x,on) {
    x.card.classList.toggle("expanded", on);
    x.toggle.textContent = on ? "閉じる ↑" : "詳細 ↓";
    x.toggle.setAttribute("aria-label", x.name + (on ? "の詳細を閉じる" : "の詳細を開く"));
    x.toggle.setAttribute("aria-expanded",String(on));
  }
  function prepareRows() {
    for (const x of cards) {
      const card = x.card, summary = el("div", "", "quick-facts");
      if (lab) {
        const use = el("span", [x.office,x.mode].join("　"));
        const fee = el("span", x.specs[3][1]);
        x.quickFee = fee;
        summary.append(use, fee);
      } else if (productMode) {
        summary.append(el("span",text(card,".product-brand a")), el("span", text(card,"[data-usage]")));
      } else {
        summary.append(el("span", [x.area, x.fields.join("・")].filter(Boolean).join("　")),
          el("span", x.products.slice(0,3).join("、") || x.note));
      }
      const toggle = el("button", "", "quick-details");
      toggle.type = "button";
      x.toggle = toggle;
      toggle.addEventListener("click", () => showDetails(x, !card.classList.contains("expanded")));
      one(".company-head",card).after(summary, toggle);
      showDetails(x,false);
    }
    assembled = true;
  }
  brief.addEventListener("click", () => {
    if (!assembled) prepareRows();
    compact = !compact;
    list.classList.toggle("compact", compact);
    brief.setAttribute("aria-pressed",String(compact));
    brief.textContent = compact ? "カード表示" : "一覧表示";
    brief.setAttribute("aria-label", brief.textContent + "に切り替える");
    render();
    track(event + "layout", {view: compact ? "list" : "cards"});
  });

  const presets = one(".product-presets",root);
  const pairOptions = presets ? all("[data-pair] option",presets) : [];
  let presetCategory = null;
  function updateExamples() {
    if (!presets || presetCategory === cat) return;
    presetCategory=cat;
    const related = item => !cat || item.dataset.groups.split(" ").includes(cat);
    const options = pairOptions.filter(related);
    presets.hidden = !options.length;
    one("[data-pair]",presets).replaceChildren(...options);
    one("[data-pair-total]",presets).textContent=" "+options.length+"組";
    const examples=all("[data-example]",presets), shortlist=examples.filter(related);
    one(".pair-links",presets).hidden=shortlist.length<=1;
    for (const b of examples) b.hidden=!shortlist.slice(0,3).includes(b);
  }
  function render() {
    const words = terms(query.value);
    const needs=proofs.filter(e=>e.checked).map(e=>e.dataset.has);
    let hits = cards.filter(({card, key}) => {
      const data = card.dataset;
      return needs.every(v=>(data.proof||"").split(" ").includes(v)) && (!cat || data.cat.split(" ").includes(cat)) &&
        (!region.value || data.area.split(" ").includes(region.value)) &&
        (!route.value || data.route.split(" ").includes(route.value)) && match(key, words);
    });
    if (lab) hits = lab.filter(cards, hits);
    const shown = compact ? cards.length : limit;
    const seen = hits.slice(0, shown), visible = new Set(seen);
    for (const item of cards) item.card.hidden = !visible.has(item);
    for (const chip of chips) chip.setAttribute("aria-pressed", String(cat === chip.dataset.cfCat));
    if (category) category.value = cat;
    if (productMode) {
      updateExamples();
      const guide = one(".field-context");
      guide.hidden = !cat;
      all("[data-field-link]", guide).forEach(link => { link.hidden = link.dataset.fieldLink !== cat; });
    }
    info.textContent = hits.length + unit + (hits.length > shown ? "中 " + shown + unit + "を表示" : "を表示");
    if (live) live.textContent = info.textContent;
    empty.hidden = hits.length !== 0;
    more.hidden = showAll.hidden = hits.length <= shown;
    more.textContent = "次の" + Math.min(12, Math.max(0, hits.length - limit)) + unit + "を表示";
    lastCount = hits.length;
    return hits;
  }
  function refilter() {
    if (!productMode && location.hash === "#j-startup" && !one('[data-has="startup"]')?.checked) {
      history.replaceState(history.state, "", location.pathname + location.search);
    }
    limit = 12;
    render();
  }
  function reset() { proofs.forEach(e=>e.checked=false); query.value = region.value = route.value = cat = ""; limit = 12; lab?.clear(cards); }
  lab?.listen(refilter);
  query.addEventListener("input", refilter);
  [region, route, ...proofs].forEach(s => s.addEventListener("change", refilter));
  category?.addEventListener("change", () => { cat = category.value; refilter(); });
  chips.forEach(chip => chip.addEventListener("click", () => {
    cat = chip.dataset.cfCat;
    refilter();
  }));
  all("[data-cf-reset]").forEach(b => b.addEventListener("click", () => { reset(); refilter(); query.focus(); }));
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
  let sheetHash = null;
  query.addEventListener("change", () => {
    if (query.value.trim()) track(event + "filter", {has_results: lastCount ? "yes" : "no"});
  });
  function reveal() {
    // 同じタブで別の共有リンクに移るときは、close で元の選択を復元してから開き直す。
    if (sheetHash !== null) {
      if (sheet.open && sheetHash !== location.hash) sheet.close();
      return;
    }
    const id = location.hash.slice(1);
    const request = productMode && id.startsWith("request-p-");
    const item = cards.find(c => c.card.id === (request ? id.slice(8) : id));
    if (id.startsWith("compare=")) {
      render();
      openExample(id.slice(8).split("+"), query);
    } else if (!productMode && id === "j-startup" && one('[data-has="startup"]')) {
      reset();
      const option = one('[data-has="startup"]');
      option.checked = true;
      render();
      requestAnimationFrame(() => {
        if (location.hash.slice(1) !== id) return;
        option.closest("fieldset").scrollIntoView({block:"start",behavior:"instant"});
        option.focus({preventScroll:true});
      });
    } else if (!productMode && id === "proposals") {
      reset(); route.value = "offer"; render();
    } else if (item) {
      if (item.card.hidden || !bounced) {
        reset();
        limit = Math.max(12, (1 + Math.floor(cards.indexOf(item) / 12)) * 12);
        render();
      }
      if (compact) showDetails(item,true);
      requestAnimationFrame(() => {
        if (location.hash.slice(1) !== id) return;
        item.card.scrollIntoView({block: item.card.clientHeight > innerHeight * .8 ? "start" : "center", behavior:"instant"});
        item.card.focus({preventScroll:true});
        if (request && !sheet.open) one("[data-ask-product]", item.card).click();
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
  function details(item, showNeeds, activeProofs) {
    const {card, name, fields, area, products, note, contact} = item;
    const sources = all(".company-sources a", card);
    return [
      ["企業", name, href(card, ".company-name a")],
      ["所在地", area || "未確認", href(card, ".office")],
      ["分野", fields.join("、")],
      ["製品・工程", products.join("、")],
      ["主な実績", note],
      ["掲載事例", all(".related-products:not([data-proof-section]) a:not(.company-field)", card).map(a => a.textContent.replace(/ →$/, "").replace(/^(宇宙向けステッピングモーター |ステッピングモーター CDA |リアクションホイール )/,"")).join("、") || "—"],
      ...activeProofs.map(([code,label])=>{
        const selector='[data-proof-section="'+code+'"] a';
        return [label, text(card,selector)?.replace(/ →$/,"") || "当サイトで掲載なし",href(card,selector)];
      }),
      ...(showNeeds ? [["公開ニーズ", text(card, ".buyer-needs").replace(/\s+/g, " ") || "—", href(card, ".buyer-needs a")]] : []),
      ["窓口", contact || "掲載なし", href(card, ".contact-line a")],
      ["窓口の対象", text(card, ".contact-line span") || "公式サイトで確認"],
      ["公式サイト", "サイトを開く ↗", href(card, ".company-links > a")],
      ["事業の根拠", sources.length ? sources[0].textContent : "公式サイト", sources[0]?.href || href(card, ".company-links > a")],
      ["事業の確認日", card.dataset.checked]
    ];
  }
  function records() {
    const selected = [...chosen.values()];
    if (lab) return selected.map(lab.record);
    if (!productMode) {
      const showNeeds = selected.some(x => one(".buyer-needs",x.card));
      const activeProofs=[["projects","基金の代表機関"],["deals","取引と協業"],["trade_count","JAXA競争入札"],["route_count","企画・技術提案"],["cases","活用事例"],["updates","関連発表"],["sales","通期決算"],["financing","資金調達"],["roles","職種の例"],["startup","J-Startup"],["registry","Gビズインフォ"]]
        .filter(([code])=>selected.some(x=>one('[data-proof-section="'+code+'"]',x.card)));
      return selected.map(x => details(x, showNeeds, activeProofs));
    }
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
    function model(item) {
      if (lab) return lab.compose(item);
      const {name,card} = item;
      return Uchu.inquiry.compose({name, brand:text(card, "[data-brand]"), kind:card.dataset.route,
        source:href(card, "[data-evidence]"), ask:text(card, "[data-ask]")});
    }
    function controls() { save.disabled = copy.disabled = !draft.value.trim(); }
    function loadDraft() {
      const item = chosen.get(select.value);
      if (!item) return;
      const saved = drafts.get(select.value);
      draft.value = saved?.value ?? model(item);
      draft.scrollTop = 0;
      note.textContent = lab && saved && saved.original !== model(item)
        ? "条件が変わりました。編集した文面を残しています。今の条件で作り直すには「この文面を初期化」を選んでください。" : "";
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
        track(event + "inquiry_open");
      }
    }
    select.addEventListener("change", loadDraft);
    toggle.addEventListener("click", () => show(panel.hidden));
    one("[data-rfq-start]").addEventListener("click", () => show(true));
    one("[data-rfq-back]").addEventListener("click", () => { show(false); toggle.focus(); one(".sheet-body", sheet).scrollTop = 0; });
    sheet.addEventListener("close", () => show(false));
    draft.addEventListener("input", () => {
      const original = drafts.get(select.value)?.original ?? model(chosen.get(select.value));
      drafts.set(select.value, {original, value:draft.value});
      note.textContent = "";
      controls();
    });
    one("[data-rfq-reset]").addEventListener("click", () => {
      if (drafts.has(select.value) && !confirm("選択中の文面だけを初期化しますか？")) return;
      drafts.delete(select.value);
      loadDraft();
    });
    Uchu.inquiry.actions({copy,save,draft,note,select});
    return refresh;
  }
  const updateInquiry = hasInquiry ? prepareInquiry() : () => {};
  const stack = one("[data-stack]"), area = one("[data-compare-table]");
  const jump = one("[data-compare-jump]");
  jump.addEventListener("change", () => {
    if (!jump.value) return;
    const target = area.querySelector("tr[data-index='" + jump.value + "']");
    if (target) {
      const scroller = area.scrollHeight > area.clientHeight + 2 ? area : one(".sheet-body",sheet);
      const sticky = stack.checked ? 12 : area.querySelector("thead").offsetHeight;
      scroller.scrollTop += target.getBoundingClientRect().top - scroller.getBoundingClientRect().top - sticky - 5;
      target.tabIndex = -1;
      target.focus({preventScroll:true});
    }
    jump.selectedIndex = 0;
  });
  function orient() {
    area.classList.toggle("comparison-rows", stack.checked);
    area.setAttribute("aria-label", stack.checked ? "項目ごとに縦に並べた比較表" : "比較表。右側が見えない場合は横へスクロール");
    area.scrollTop = area.scrollLeft = 0;
  }
  stack.addEventListener("change", orient);
  function comparison() {
    updateInquiry();
    status.textContent = "";
    shared.hidden = true;
    diff.disabled = chosen.size <= 1;
    if (diff.disabled) diff.checked = false;
    const table = el("table", "", "compare-table"), data = records();
    table.dataset.count = data.length;
    const repeats = data.map(c => data.filter(d => d[0][1] === c[0][1]).length > 1);
    const names = data.map((c,i) => (lab && repeats[i] ? c[1][1] + "　" : "") + c[0][1]);
    table.append(el("caption", "選択した" + data.length + unit + "の比較", "visually-hidden"));
    const head = table.createTHead(), body = table.createTBody();
    jump.replaceChildren(new Option("項目に移動 ↓",""));
    data[0].forEach(([title], n) => {
      if (n && diff.checked && data.every(c => c[n][1] === data[0][n][1] && c[n][2] === data[0][n][2])) return;
      const row = (n ? body : head).insertRow();
      row.dataset.index = n;
      if (n) jump.append(new Option(title, n));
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
        } else cell.textContent = n ? value : names[i];
        const short = el("span", (i+1) + (n ? "　" + names[i] : ""), "compare-key");
        short.setAttribute("aria-hidden", "true");
        cell.prepend(short);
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
    area.replaceChildren(table);
    orient();
  }
  let previous = null;
  function showCompare(trigger, inquiry = false) {
    diff.checked = false;
    stack.checked = chosen.size > 2 && matchMedia("(max-width: 710px)").matches;
    comparison();
    sheet._returnTo = trigger;
    sheetHash = location.hash;
    sheet.showModal();
    one(".sheet-body", sheet).scrollTop = 0;
    if (inquiry) one("[data-rfq-start]").click();
    else track(event + "compare", {items_count: chosen.size});
  }
  function openExample(ids, trigger, inquiry = false) {
    if (sheet.open || !ids.length || ids.length > maximum || new Set(ids).size !== ids.length) return;
    const entries = ids.map(id => cards.find(x => x.card.id === id));
    if (entries.some(x => !x)) return;
    if (chosen.size || inquiry || lab && trigger.hasAttribute("data-example")) previous = new Map(chosen);
    chosen.clear();
    for (const item of entries) chosen.set(item.card.id, item);
    // 個別の下書きでは背面の比較リストを切り替えない。
    if (!inquiry) setPicked();
    showCompare(trigger, inquiry);
  }
  for (const item of cards) one("[data-ask-product]", item.card)?.addEventListener("click", e =>
    openExample([item.card.id], e.currentTarget, true));
  sheet.addEventListener("close", () => {
    if (previous) {
      chosen.clear();
      previous.forEach((value, key) => chosen.set(key, value));
      previous = null;
      setPicked();
    }
    const navigated = sheetHash !== location.hash;
    sheetHash = null;
    if (navigated) return reveal();
    if (/^#(compare=|request-p-)/.test(location.hash)) history.replaceState(history.state, "", location.pathname + location.search);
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
      if (lab) record["全出典"] = all("[data-ref]", item.card).map(a => a.href).join(" ");
      if (!hasInquiry) record["事業の出典一覧"] = all(".company-sources a", item.card).map(a => a.href).join(" ");
      return record;
    });
    const keys = [...new Set(rows.flatMap(row => Object.keys(row)))];
    const quote = v => '"' + String(v ?? "").replace(/^\s*[=+\-@]/, s => "'" + s).replace(/"/g, '""') + '"';
    const csv = [keys, ...rows.map(r => keys.map(k => r[k]))].map(line => line.map(quote).join(",")).join("\r\n");
    const a = el("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + csv + "\r\n"], {type:"text/csv;charset=utf-8"}));
    a.download = lab ? "uchu-" + root.dataset.labs + ".csv" : productMode ? "uchu-products.csv" : "uchu-companies.csv";
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    track(event + "export", {items_count: chosen.size});
  });
  window.addEventListener("hashchange", reveal);
  reveal();
})();
