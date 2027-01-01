/* すべての予定と実績をHTMLで提供し、ブラウザ内で絞り込む。 */
(() => {
  "use strict";
  const {one, all, el, searchKey, terms, match, flightScopes} = Uchu;
  const board = one(".flight-board"), search = one("[data-flight-q]");
  const country = one("[data-flight-country]"), group = one("[data-flight-group]");
  const japan = one("[data-japan-only]"), live = one("[data-video-only]");
  const date = one("[data-flight-date]"), clear = one("[data-clear-date]");
  const steps = all("[data-pick-date]"), caption = one("[data-date-caption]");
  const nextDate = one("[data-next-date]"), panel = one("[data-current-flights]");
  const help = caption.textContent;
  const layouts = all("[data-layout]", board);
  const sections = all("[data-flight-section]").map(section => ({
    section, kind:section.dataset.flightSection,
    rows:all(".launch-card", section).map(card => ({
      card, date:card.dataset.day, key:searchKey([card.dataset.region, card.dataset.rocket, card.dataset.provider,
        card.dataset.day || "", ...all(".card-title,.launch-specs,.card-meta,.net-abs,.card-live", card).map(n => n.textContent)].join(" ")),
      region:card.dataset.region, video:!!one(".card-live a",card)
    })),
    first:section.dataset.flightSection === "dated" ? 12 : 6,
    more:one("[data-flight-more]", section), every:one("[data-flight-all]", section)
  }));
  let video = false;
  function render() {
    let count = 0;
    const words = terms(search.value);
    const counts = new Map();
    let nearest;
    for (const s of sections) {
      // 曜日ボタンと「次の予定」も、検索欄・射場・予定区分・中継の条件を共有する。
      const matching = group.value && group.value !== s.kind ? [] : s.rows.filter(r =>
        (!country.value || r.region === country.value) && (!video || r.video) && match(r.key, words));
      for (const r of matching) {
        if (!r.date) continue;
        counts.set(r.date, (counts.get(r.date) || 0) + 1);
        if (date.value && s.kind === "dated" && r.date > date.value && r.date >= panel.dataset.currentFlights &&
            (!nearest || r.date < nearest.date)) nearest = r;
      }
      s.hits = date.value ? matching.filter(r => date.value === r.date) : matching;
      const n = s.hits.length;
      s.section.hidden = !n;
      count += n;
      one("[data-flight-hits]", s.section).textContent = n + "件";
      const visible = new Set(s.hits.slice(0,s.limit));
      for (const row of s.rows) row.card.hidden = !visible.has(row);
      s.more.hidden = s.every.hidden = n <= s.limit;
      s.more.textContent = "次の" + Math.max(0,Math.min(12,n-s.limit)) + "件を表示";
    }
    japan.setAttribute("aria-pressed", String(country.value === "日本"));
    live.setAttribute("aria-pressed", String(video));
    clear.hidden = !date.value;
    for (const b of steps) {
      b.setAttribute("aria-pressed", String(b.dataset.pickDate === date.value));
      one("b",b).textContent = (counts.get(b.dataset.pickDate) || 0) + "件";
    }
    nextDate.hidden = !!count || !nearest;
    if (!nextDate.hidden) {
      const data = nearest.card.dataset;
      nextDate.dataset.nextDate = nearest.date;
      nextDate.replaceChildren(el("span","同じ条件で次の予定を見る →"),
        el("b",nearest.date.replaceAll("-","/")+"　"+data.flightName));
    }
    const target = [search.value.trim(),country.value].filter(Boolean).join("・");
    caption.textContent = !date.value ? help : date.value.replaceAll("-", "/") + (target ? "「"+target+"」" : "") + " の検索結果は" + count + "件です。"
      + (count ? "下の一覧で詳細を確認できます。" : "日付を解除すると、ほかの日や日付未定の予定も検索できます。");
    const done = sections.find(s => s.kind === "result")?.hits.length || 0;
    one("[data-flight-count]").textContent = done && count > done ?
      `予定${count-done}件・結果${done}件` : count + "件";
    one("[data-flight-empty]").hidden = count > 0;
  }
  function filter() { for (const s of sections) s.limit = s.first; render(); }
  function reset() { date.value = country.value = search.value = group.value = ""; video = false; filter(); }
  function applyScope(scope) {
    country.value = scope === "jp" ? "日本" : "";
    search.value = scope === "jp" ? "" : flightScopes.get(scope);
    group.value = ""; video = false;
  }
  function reveal() {
    const id = location.hash.slice(1);
    const scoped = id.match(/^scope=([a-z0-9]+)$/);
    if (scoped && flightScopes.has(scoped[1])) {
      applyScope(scoped[1]);
      date.value = "";
      filter();
      one("#flight-filter").scrollIntoView({block:"start"});
      return;
    }
    const link = id.match(/^day=(\d{4}-\d{2}-\d{2})(?:&scope=([a-z0-9]+))?$/);
    if (link) {
      const [,day,scope] = link;
      if (scope && !flightScopes.has(scope)) return;
      const probe = document.createElement("input");
      probe.type = "date"; probe.value = day;
      if (!probe.value) return;
      if (scope) applyScope(scope);
      date.value = day;
      filter();
      if (date.value) one("#week").scrollIntoView({block:"start"});
      return;
    }
    if (!id.startsWith("launch-")) return;
    const card = document.getElementById(id);
    const s = sections.find(s => s.section.contains(card));
    if (!s) return;
    if (!s.hits.some(r => r.card === card)) reset();
    const pos = s.hits.findIndex(r => r.card === card);
    s.limit = Math.max(s.limit, Math.ceil((pos+1)/12)*12);
    render();
    requestAnimationFrame(() => { card.focus({preventScroll:true}); card.scrollIntoView({block:"center", behavior:"instant"}); });
  }
  for (const s of sections) {
    for (const b of [s.more,s.every]) b.addEventListener("click", () => {
      const item = s.hits[s.limit];
      s.limit = b === s.every ? s.rows.length : s.limit + 12;
      render();
      if (item) { item.card.focus({preventScroll:true}); item.card.scrollIntoView({block:"start"}); }
    });
  }
  for (const b of layouts) b.addEventListener("click", () => {
    board.classList.toggle("as-list", b.dataset.layout === "list");
    for (const other of layouts) other.setAttribute("aria-pressed",String(b === other));
  });
  function selectDay(next) {
    date.value = next;
    filter();
    const scope = location.hash.match(/[#&](scope=[a-z0-9]+)$/)?.[1] || "";
    history.replaceState(null, "", next ? "#day=" + next + (scope ? "&"+scope : "") : "#" + (scope || "week"));
  }
  for (const b of steps) b.addEventListener("click", () => {
    selectDay(date.value === b.dataset.pickDate ? "" : b.dataset.pickDate);
  });
  nextDate.addEventListener("click", () => {
    selectDay(nextDate.dataset.nextDate);
    const first = one(".launch-card:not([hidden])",board);
    if (first) { first.focus({preventScroll:true}); first.scrollIntoView({block:"start"}); }
    else date.focus();
  });
  panel.addEventListener("flight-day-change", render);
  date.addEventListener("change", () => selectDay(date.value));
  clear.addEventListener("click", () => { selectDay(""); date.focus(); });
  function changed() {
    if (/^#(?:day=[0-9-]+&)?scope=/.test(location.hash))
      history.replaceState(null,"",date.value ? "#day="+date.value : "#week");
    filter();
  }
  search.addEventListener("input", changed);
  for (const el of [group,country]) el.addEventListener("change", changed);
  for (const el of all("[data-flight-reset]")) el.addEventListener("click", () => { reset(); if (/^#(?:day|scope)=/.test(location.hash)) history.replaceState(null, "", "#week"); search.focus(); });
  japan.addEventListener("click", () => { country.value = country.value === "日本" ? "" : "日本"; changed(); });
  live.addEventListener("click", () => { video = !video; changed(); });
  // 同じアンカーを再度選んでも hashchange は発火しない。非表示の便も開けるようにする。
  board.addEventListener("click", e => {
    const a = e.target.closest('a[href^="#launch-"]');
    if (!a || a.hash !== location.hash || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    reveal();
  });
  window.addEventListener("hashchange", reveal);
  window.addEventListener("pageshow", () => { render(); reveal(); });
  filter();
  reveal();
})();
