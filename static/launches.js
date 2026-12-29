/* すべての予定と実績をHTMLで提供し、ブラウザ内で絞り込む。 */
(() => {
  "use strict";
  const {one, all, norm, terms, match} = Uchu;
  const board = one(".flight-board"), search = one("[data-flight-q]");
  const country = one("[data-flight-country]"), group = one("[data-flight-group]");
  const japan = one("[data-japan-only]"), live = one("[data-video-only]");
  const layouts = all("[data-layout]", board);
  const sections = all("[data-flight-section]").map(section => ({
    section, kind:section.dataset.flightSection,
    rows:all(".launch-card", section).map(card => ({
      card, key:norm([card.dataset.region, card.dataset.rocket, card.dataset.provider, card.textContent].join(" ")),
      region:card.dataset.region, video:!!one(".card-live a",card)
    })),
    first:section.dataset.flightSection === "dated" ? 12 : 6,
    more:one("[data-flight-more]", section), every:one("[data-flight-all]", section)
  }));
  let video = false;
  function render() {
    let count = 0;
    const words = terms(search.value);
    for (const s of sections) {
      s.hits = group.value && group.value !== s.kind ? [] : s.rows.filter(r =>
        (!country.value || r.region === country.value) && (!video || r.video) && match(r.key, words));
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
    const done = sections.find(s => s.kind === "result").hits.length;
    one("[data-flight-count]").textContent = done && count > done ?
      `予定${count-done}件・結果${done}件` : count + "件";
    one("[data-flight-empty]").hidden = count > 0;
  }
  function filter() { for (const s of sections) s.limit = s.first; render(); }
  function reset() { country.value = search.value = group.value = ""; video = false; filter(); }
  function reveal() {
    const id = location.hash.slice(1);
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
  search.addEventListener("input", filter);
  for (const el of [group,country]) el.addEventListener("change", filter);
  for (const el of all("[data-flight-reset]")) el.addEventListener("click", () => { reset(); search.focus(); });
  japan.addEventListener("click", () => { country.value = country.value === "日本" ? "" : "日本"; filter(); });
  live.addEventListener("click", () => { video = !video; filter(); });
  window.addEventListener("hashchange", reveal);
  window.addEventListener("pageshow", () => { render(); reveal(); });
  filter();
  reveal();
})();
