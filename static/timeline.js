/* 年表・企業一覧とも公開済みの行を端末内で絞り込む。 */
(() => {
  "use strict";
  const {one, all, el, searchKey, terms, match} = Uchu;
  const root = one("[data-log-book]");
  const select = one("[data-choose-log]", root);
  const panels = all("[data-log]", root), saved = new WeakMap();
  const pageUrl = location.origin + location.pathname;
  const columns = JSON.parse(root.dataset.columns);
  let active;

  function exportRows(panel, hits, kind) {
    if (!hits.length) return;
    const data = [columns];
    for (const {item, day} of hits) {
      const text = q => one(q, item)?.textContent || "";
      const url = q => one(q, item)?.href || "";
      data.push([panel.dataset.log, day, text("[data-when]"), text("[data-kind-label]"), text("[data-name]"),
        text("h3 a"), text(".log-amount b"), text(".log-amount strong"), text(".log-detail"),
        url("[data-source]"), url("[data-link]"), url("[data-extra]"), url("[data-other]"),
        item.dataset.checked, pageUrl + "#" + item.id]);
    }
    function quote(x) {
      const safe = /^[\s\uFEFF]*[=+\-@＝＋－＠]/.test(x) ? "'" + x : x;
      return '"' + safe.replaceAll('"','""') + '"';
    }
    const blob = new Blob(["\ufeff",data.map(row => row.map(quote).join(",")).join("\r\n"),"\r\n"],
      {type:"text/csv;charset=utf-8"});
    const link = el("a");
    link.href = URL.createObjectURL(blob);
    link.download = "uchu-" + panel.id + (kind ? "-" + kind : "") + ".csv";
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  function filters(panel) {
    const small = matchMedia("(max-width:760px)").matches;
    one(".log-about", panel).open = !small;
    one(".log-options", panel).open = !small;
    const list = one(".log-events", panel);
    const records = all("[data-event]", list).map(item => ({
      item, day:one("time", item)?.dateTime || "", key:searchKey(item.textContent)
    }));
    const kind = one("[data-log-kind]", panel), year = one("[data-log-year]", panel);
    const box = one("[data-log-text]", panel), order = one("[data-log-order]", panel);
    const result = one("[data-log-result]", panel), empty = one("[data-log-empty]", panel);
    const applied = one("[data-log-applied]", panel);
    const print = one("[data-log-print]", panel), save = one("[data-log-save]", panel);
    let sorted = records, hits, direction = "desc", example = false;
    function redraw() {
      if (direction !== order.value) {
        direction = order.value;
        sorted = direction === "desc" ? records : [...records].sort((a, b) =>
          (a.day || "9999").localeCompare(b.day || "9999"));
        list.append(...sorted.map(r => r.item));
      }
      const words = terms(box.value);
      hits = sorted.filter(({item,day,key}) => {
        const show = (!kind.value || item.dataset.event === kind.value)
          && (!year.value || (day.slice(0,4) || "unknown") === year.value)
          && (!words.length || match(key, words));
        item.hidden = !show;
        return show;
      });
      result.textContent = hits.length + " / " + records.length + "行";
      const conditions = [kind.value && kind.selectedOptions[0].textContent.replace(/（\d+）$/, ""),
        year.value && year.selectedOptions[0].textContent,
        box.value.trim() && "「"+box.value.trim()+"」", order.value === "asc" && "古い順"].filter(Boolean);
      applied.hidden = !conditions.length;
      applied.textContent = conditions.length ? "表示条件　" + conditions.join("・") : "";
      empty.hidden = !!hits.length;
      save.disabled = print.disabled = !hits.length;
      const target = document.getElementById(location.hash.slice(1));
      if (target?.hidden && panel.contains(target)) history.replaceState(history.state, "", "#" + panel.id);
    }
    function reset(sample = "") {
      kind.value = year.value = "";
      box.value = sample;
      example = !!sample;
      order.value = "desc";
      redraw();
    }
    function changed(clear = false) {
      const current = document.getElementById(location.hash.slice(1));
      if (current?.hasAttribute("data-log-sample") && panel.contains(current))
        history.replaceState(history.state, "", "#" + panel.id);
      example = false;
      if (clear) reset(); else redraw();
    }
    [kind, year, order].forEach(x => x.addEventListener("change", () => changed()));
    box.addEventListener("input", () => changed());
    one("[data-log-clear]", panel).addEventListener("click", () => changed(true));
    save.addEventListener("click", () => exportRows(panel, hits, kind.value));
    print.addEventListener("click", () => {
      document.body.classList.add("print-timeline");
      window.print();
    });
    return {redraw, reset, fromExample: () => example};
  }
  function display(panel, target) {
    if (active !== panel) {
      panels.forEach(x => { x.hidden = x !== panel; });
      active = panel;
      select.value = panel.id;
    }
    if (!saved.has(panel)) saved.set(panel, filters(panel));
    const ui = saved.get(panel);
    if (target?.dataset.logSample) ui.reset(target.dataset.logSample);
    else if ((target === panel && ui.fromExample()) || (target?.matches("[data-event]") && target.hidden)) ui.reset();
    else ui.redraw();
  }
  function go(focus = true) {
    const target = document.getElementById(location.hash.slice(1));
    const panel = target?.closest("[data-log]");
    display(panel || active || document.getElementById(select.value) || panels[0], target);
    if (panel && focus) {
      const where = target.hasAttribute("data-log-sample") ? panel : target;
      where.focus({preventScroll:true});
      where.scrollIntoView({block:"start"});
    }
  }
  select.addEventListener("change", () => {
    if (location.hash === "#" + select.value) go();
    else location.hash = select.value;
  });
  window.addEventListener("hashchange", () => go());
  window.addEventListener("afterprint", () => document.body.classList.remove("print-timeline"));
  window.addEventListener("pageshow", () => {
    document.body.classList.remove("print-timeline");
    go(false);
  });
  root.addEventListener("click", ev => {
    const a = ev.target.closest("a[href]");
    if (a && !ev.metaKey && !ev.ctrlKey && a.hash && a.hash === location.hash &&
        a.pathname === location.pathname && a.origin === location.origin) go();
  });
  go();

  const byName = one("[data-log-company]"), byProof = one("[data-log-proof]");
  const count = one("[data-log-count]"), noFirms = one("[data-no-firms]");
  const index = all(".log-companies [data-index]").map(item =>
    ({item, key:searchKey(item.dataset.index), kinds:item.dataset.kinds.split(" ")}));
  function find() {
    const words = terms(byName.value);
    let n=0;
    for (const {item, key, kinds} of index) {
      item.hidden = !!((byProof.value && !kinds.includes(byProof.value)) || (words.length && !match(key, words)));
      if (!item.hidden) n++;
    }
    count.textContent = n + " / " + index.length + "社";
    noFirms.hidden = !!n;
  }
  byName.addEventListener("input", find);
  byProof.addEventListener("change", find);
  one("[data-lookup-clear]").addEventListener("click", () => {
    byName.value = byProof.value = "";
    find();
  });
  window.addEventListener("pageshow",find);
  find();
})();
