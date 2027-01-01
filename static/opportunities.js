/* 期限は時刻のある日程だけ分単位で扱う。入力メモを保存・送信・URLに転記しない。 */
(() => {
  "use strict";
  const {one, all, el, searchKey, terms, match, showSearch, track} = window.Uchu;
  const states = all("[data-time-state]");
  function clock() {
    const now = Date.now();
    for (const node of states) {
      const d = node.dataset;
      const state = now >= Date.parse(d.stop) ? "past" : now >= Date.parse(d.begin) ? "current" : "upcoming";
      if (state !== d.timeState) {
        d.timeState = state;
        node.textContent = d[state];
      }
      const save = node.closest("li")?.querySelector("[data-meet-save]");
      if (save) save.hidden = state === "past";
    }
  }
  clock();
  window.addEventListener("pageshow", clock);
  document.addEventListener("visibilitychange", clock);
  setInterval(() => { if (!document.hidden) clock(); }, 15000);
  all("[data-meet-save]").forEach(link => link.addEventListener("click", () => track("matching_calendar")));

  const root = one("[data-needs]");
  if (!root) return;
  const q = one("[data-need-query]"), region = one("[data-need-source]"), field = one("[data-need-field]");
  const process = one("[data-need-process]"), buyer = one("[data-need-buyer]"), chips = all("[data-condition]");
  const selects = [region, process, field, buyer], count = one("[data-need-count]"), live = one("[data-need-status]");
  const cards = all(".need", root).map(card => ({
    card, d: card.dataset, code: card.dataset.code, key: searchKey(card.dataset.search), label: one(".need-top a", card).textContent,
    title: one("h3", card).textContent, fact: one(".need-fact", card).textContent, tip: one(".need-tip span", card).textContent,
    conditions: all(".need-tags span", card).map(s => s.textContent).join("、"), pick: one("[data-pick-need]", card),
    pdf: one(".need-pdf", card).href, url: one(".need-meet", card).href
  }));
  const byCode = new Map(cards.map(x => [x.code, x]));
  const more = one("[data-need-more]"), allRows = one("[data-need-all]");
  const step = 12, max = 5;
  let limit = step, hits = [];
  const picked = new Set(), pages = new Map(), dlg = one(".need-sheet"), feedback = one("[data-need-feedback]");
  const panel = one("[data-need-pages]"), clip = one("[data-need-clipboard]"), sheetBody = one(".sheet-body", dlg);
  const inputLabels = ["対応できる工程と設備", "外注範囲・品質記録", "試作数と納期の目安", "事務局に確認すること"];

  const skillStatus = one("[data-skill-status]");
  const scopes = all("[data-scope-key]",root), tables = all("[data-table-key]",root);
  const column = one("[data-condition-column]");
  const bySkill = new Map(all("[data-skill]",root).map(x=>[x.id,x.dataset]));
  function tableScope(key) {
    scopes.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.scopeKey===key)));
    tables.forEach(t=>t.hidden=t.dataset.tableKey!==key);
  }
  function tableColumn() {
    all("[data-cond]",root).forEach(x=>x.classList.toggle("active-col", x.dataset.cond===column.value));
  }
  scopes.forEach(b=>b.addEventListener("click",()=>tableScope(b.dataset.scopeKey)));
  column.addEventListener("change",tableColumn);
  tableScope("space");
  tableColumn();

  const clearBuyer = one("[data-buyer-clear]");
  clearBuyer.addEventListener("click", () => { buyer.value = ""; filter(); buyer.focus(); });
  function render(reveal) {
    clearBuyer.hidden = !buyer.value;
    clearBuyer.textContent = "買い手　" + buyer.value;
    clearBuyer.setAttribute("aria-label", clearBuyer.textContent + "の絞り込みを解除");
    const raw = q.value.normalize("NFKC").replace(/[‐‑‒–—－]/g, "-");
    const ref = raw.match(/(?:^|北海道|長野|\s)([1-9])-([0-9]{1,2}|[A-Fa-f])(?=$|\s)/);
    const words = terms(ref ? raw.replace(ref[1] + "-" + ref[2], " ") : raw);
    const flags = chips.filter(b => b.getAttribute("aria-pressed") === "true").map(b => b.dataset.condition);
    hits = cards.filter(({d, key}) => (!ref || d.code.slice(1) === ref[1] + "-" + ref[2].toLowerCase())
      && (!region.value || d.source === region.value)
      && (field.value === "space" ? !["航空","成層圏気球"].includes(d.field) : !field.value || d.field === field.value)
      && (!buyer.value || d.buyer === buyer.value)
      && (!process.value || d.process.includes(process.value)) && flags.every(f => d.flags.includes(f))
      && match(key, words));
    if (reveal && !hits.includes(reveal)) { reset(); render(reveal); return; }
    if (reveal) limit = Math.max(limit, step * Math.ceil((hits.indexOf(reveal) + 1) / step));
    const visible = new Set(hits.slice(0,limit));
    for (const x of cards) x.card.hidden = !visible.has(x);
    count.textContent = hits.length + "件" + (visible.size < hits.length ? "中 " + visible.size + "件を表示" : "");
    if (live) live.textContent = count.textContent;
    one("[data-need-empty]").hidden = !!hits.length;
    one("[data-need-more-row]").hidden = visible.size >= hits.length;
    more.textContent = "さらに" + Math.min(step, hits.length - visible.size) + "件を表示";
    allRows.hidden = hits.length - visible.size <= step;
  }
  function clearFragment() {
    if (/^#(buyer-|source-|need-|plan=|skill-)/.test(location.hash)) history.replaceState(history.state, "", location.pathname + location.search);
  }
  function filter() { limit = step; skillStatus.hidden=true; clearFragment(); render(); }
  function reset() {
    skillStatus.hidden=true;
    q.value = "";
    selects.forEach(s => s.value = "");
    chips.forEach(b => b.setAttribute("aria-pressed", "false"));
    limit = step;
  }
  function next(n) {
    const x = hits[limit];
    limit += n;
    render();
    if (x) { x.card.focus({preventScroll:true}); x.card.scrollIntoView({block:"start"}); }
  }
  more.addEventListener("click", () => next(step));
  allRows.addEventListener("click", () => next(cards.length));
  q.addEventListener("input", filter);
  selects.forEach(s => s.addEventListener("change", filter));
  chips.forEach(b => b.addEventListener("click", () => {
    b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
    filter();
  }));
  all("[data-need-reset]").forEach(b => b.addEventListener("click", () => { reset(); filter(); q.focus(); }));
  one("[data-need-site]").addEventListener("click", () => showSearch(q.value || buyer.value || field.value));
  q.addEventListener("change", () => { if (q.value.trim()) track("needs_filter", {has_results:hits.length ? "yes" : "no"}); });

  function refresh() {
    const n = picked.size;
    for (const x of cards) {
      const active = picked.has(x);
      x.pick.disabled = !active && n >= max;
      x.pick.setAttribute("aria-pressed", String(active));
      x.pick.setAttribute("aria-label", x.label + (active ? "をシートから外す" : "を提案準備シートに追加"));
      x.pick.textContent = active ? "✓ 追加済み" : n >= max ? "5件まで" : "＋ シートに追加";
      x.card.classList.toggle("picked", active);
    }
    one("[data-needs-bar]").hidden = n === 0;
    one("[data-sheet-count]").textContent = n + "件" + (n === max ? "（上限）" : " 選択中");
    one("[data-need-names]").textContent = [...picked].map(x => x.label).join("、");
    document.body.classList.toggle("has-picked", n > 0);
  }
  for (const x of cards) x.pick.addEventListener("click", () => {
    if (picked.has(x)) picked.delete(x);
    else if (picked.size < max) picked.add(x);
    refresh();
  });
  one("[data-need-clear]").addEventListener("click", () => {
    const last = [...picked].reverse().find(x => !x.card.hidden);
    picked.clear(); refresh();
    (last?.pick || q).focus({preventScroll:!!last});
  });
  function link(text, url) {
    const a = el("a", text);
    a.href = url; a.rel = "noopener"; a.target = "_blank";
    return a;
  }
  function stepText(x) {
    return (x.d.source === "nagano" ? "事務局へ第2部の申込・同日までに別途提案書を提出。申込期限 " : "北海道の交流会の申込期限 ") + x.d.date + "（日本時間）";
  }
  function makePage(x) {
    if (pages.has(x)) return pages.get(x);
    const page = el("section", "", "plan-page");
    page.append(el("p", x.label + "　" + x.d.buyer + "　／　" + x.d.field, "meet-label"),
      el("h3", x.title), el("p", x.fact), el("p", "提案の準備　" + x.tip, "need-tip"),
      el("p", stepText(x), "plan-deadline"));
    const links = el("div", "", "plan-links");
    links.append(link("公開資料 ↗", x.pdf), link("参加条件・手続き ↗", x.url),
      link("UCHU　" + x.label + " ↗", location.origin + location.pathname + "#need-" + x.code));
    const inputs = el("div", "", "plan-notes");
    inputLabels.forEach(title => {
      const label = el("label", title), input = el("textarea"), print = el("span", "", "plan-print");
      input.rows = 2;
      input.maxLength = 450;
      input.autocomplete = "off";
      input.spellcheck = false;
      input.setAttribute("autocorrect","off");
      input.addEventListener("input", () => { print.textContent = input.value; feedback.textContent = ""; clip.hidden = true; });
      label.append(input,print); inputs.append(label);
    });
    page.append(links,inputs);
    pages.set(x,page);
    return page;
  }
  function show(origin) {
    if (!picked.size) return;
    dlg._returnTo = origin;
    panel.replaceChildren(...[...picked].map(makePage));
    feedback.textContent = "";
    clip.value = ""; clip.hidden = true;
    dlg.showModal(); sheetBody.scrollTop = 0;
    track("needs_sheet", {items_count:picked.size});
  }
  function preset(ids, origin) {
    const rows = ids.slice(0,max).map(k => byCode.get(k)).filter(Boolean);
    if (!rows.length) return;
    picked.clear(); rows.forEach(x => picked.add(x));
    refresh(); show(origin);
  }
  all("[data-pair]").forEach(b => b.addEventListener("click", () => preset(b.dataset.pair.split(" "),b)));
  one("[data-need-show]").addEventListener("click", e => show(e.currentTarget));
  one("[data-need-back]").addEventListener("click", () => dlg.close());
  dlg.addEventListener("close", () => {
    if (location.hash.startsWith("#plan=")) clearFragment();
  });
  one("[data-need-up]").addEventListener("click", () => {
    sheetBody.scrollTop = 0; one("[data-need-txt]").focus({preventScroll:true});
  });
  function download(body, mime, name) {
    const a = el("a");
    const url = URL.createObjectURL(new Blob([body], {type:mime + ";charset=utf-8"}));
    a.href = url; a.download = "uchu-needs." + name;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    feedback.textContent = "保存用のファイルを作りました。";
    track("needs_export", {file_type:name, items_count:picked.size});
  }
  const notes = x => all("textarea", makePage(x)).map(t => t.value);
  function draft() {
    return ["UCHU　提案準備シート（社内検討用）",
      "申込前に最新の案内を確認してください。長野の相談・提出は事務局を通してください。",
      ...[...picked].map(x => ["", x.label + "　" + x.d.buyer + "　" + x.d.field, x.title, x.fact, "提案の準備　" + x.tip,
        stepText(x), "公開資料　" + x.pdf, "手続き　" + x.url, "",
        ...notes(x).map((s,i) => "【" + inputLabels[i] + "】\n" + (s || "（未記入）"))].join("\n"))].join("\n");
  }
  async function copy(s,success) {
    try {
      await navigator.clipboard.writeText(s);
      clip.value = ""; clip.hidden = true;
      feedback.textContent = success;
    } catch {
      clip.hidden = false; clip.value = s; clip.focus(); clip.select();
      feedback.textContent = "下の欄を選択し、手動でコピーしてください。";
    }
  }
  one("[data-need-txt]").addEventListener("click", () => download(draft(),"text/plain","txt"));
  one("[data-need-copy]").addEventListener("click", () => copy(draft(),"メモを含めてコピーしました。"));
  one("[data-need-share]").addEventListener("click", () => {
    const link = location.origin + location.pathname + "#plan=" + [...picked].map(x => x.code).join("+");
    copy(link,"選んだ番号のリンクをコピーしました。メモは含みません。");
  });
  one("[data-need-print]").addEventListener("click", () => window.print());
  one("[data-need-csv]").addEventListener("click", () => {
    const rows = [["資料と番号","掲載名","分野","内容","公開条件","提案の準備","申込期限（日本時間）","公開資料","手続き",...inputLabels],
      ...[...picked].map(x => [x.label,x.d.buyer,x.d.field,x.title,x.fact,x.tip,x.d.date,x.pdf,x.url,...notes(x)])];
    // 表計算ソフトが利用者の入力した文字列を数式として扱わないようにする。
    const cell = s => '"' + (/^[\s\u0000-\u001f]*[=+\-@＝＋－＠]/.test(s) ? "'" : "") + s.replace(/"/g,'""') + '"';
    download("\ufeff" + rows.map(r => r.map(cell).join(",")).join("\r\n") + "\r\n","text/csv","csv");
  });
  function reveal() {
    const hash = location.hash.slice(1);
    if (hash.startsWith("plan=")) { preset(hash.slice(5).split("+"), one("[data-need-show]")); return; }
    const skill=bySkill.get(hash);
    if (skill) {
      reset();
      field.value = skill.skill==="space" ? "space" : "";
      process.value = skill.tag==="any" ? "" : skill.tag;
      if (skill.flag!=="total") {
        chips.find(b=>b.dataset.condition===skill.flag).setAttribute("aria-pressed","true");
        column.value=skill.flag;
        tableColumn();
      }
      tableScope(skill.skill);
      render();
      one("[data-skill-description]").textContent=skill.label;
      skillStatus.hidden=false;
      skillStatus.scrollIntoView({block:"start",behavior:"instant"});
      skillStatus.focus({preventScroll:true});
      return;
    }
    if (hash.startsWith("buyer-")) {
      const opt = [...buyer.options].find(o => o.dataset.id === hash.slice(6));
      if (opt) {
        reset(); buyer.value = opt.value; render();
        one("[data-need-count]").scrollIntoView({block:"start",behavior:"instant"});
        clearBuyer.focus({preventScroll:true});
      }
      return;
    }
    if (hash.startsWith("source-") && [...region.options].some(o => o.value === hash.slice(7))) {
      reset(); region.value = hash.slice(7); render();
      one("#find-needs").scrollIntoView({block:"start",behavior:"instant"}); return;
    }
    const x = hash.startsWith("need-") && byCode.get(hash.slice(5));
    if (!x) return;
    render(x); x.card.focus({preventScroll:true});
    x.card.scrollIntoView({block:"start",behavior:"instant"});
  }
  render(); refresh(); reveal();
  window.addEventListener("hashchange", reveal);
  root.addEventListener("click", e => {
    const a = e.target.closest('a[href^="#need-"],a[data-skill-link]');
    if (a && a.hash === location.hash) reveal();
  });
})();
