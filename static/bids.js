/* ブラウザで開いたまま締切をまたいだときも、期限前のままにしない。 */
(() => {
  "use strict";
  const {one, all, terms, searchKey, match, track} = Uchu;
  const root = one("[data-bids]");
  const rows = all("[data-bid-state]").map(card => ({card, key:searchKey(card.textContent)}));
  const sections = all("[data-bid-group]");
  const groups = Object.fromEntries(sections.map(s => [s.dataset.bidGroup, s]));
  const preview = one("[data-bid-preview]");
  const query = one("[data-bid-q]"), issuer = one("[data-bid-org]"), field = one("[data-bid-field]");
  const buttons = all("[data-status]", root || document);
  const feedback = one("[data-bid-result]");
  let state = "active";
  function isState(s, filter) {
    return filter === "all" || filter === s || (filter === "active" && (s === "open" || s === "check"));
  }
  const clearIssuer = one("[data-issuer-clear]");
  clearIssuer?.addEventListener("click", () => { issuer.value = ""; render(); issuer.focus(); });
  function render() {
    if (!root) return;
    clearIssuer.hidden = !issuer.value;
    clearIssuer.textContent = "発注機関　" + issuer.value;
    clearIssuer.setAttribute("aria-label", issuer.value + "の絞り込みを解除");
    const words = terms(query.value);
    const filtered = rows.filter(({card, key}) =>
      (!issuer.value || issuer.value === card.dataset.issuer) &&
      (!field.value || field.value === card.dataset.field) && match(key, words));
    const hits = new Set(filtered.filter(r => isState(r.card.dataset.bidState, state)));
    for (const row of rows) row.card.hidden = !hits.has(row);
    for (const section of sections) {
      const n = all(".bid-card:not([hidden])", section).length;
      section.hidden = n === 0;
      one("h2 span", section).textContent = n + "件";
    }
    for (const button of buttons) {
      const s = button.dataset.status;
      one("span", button).textContent = filtered.filter(r => isState(r.card.dataset.bidState, s)).length;
      button.setAttribute("aria-pressed", String(s === state));
    }
    feedback.textContent = hits.size + "件を表示";
    one("[data-bid-empty]").hidden = hits.size > 0;
    one("[data-show-archive]").hidden = !filtered.length || state === "all";
  }
  function reset() {
    query.value = issuer.value = field.value = "";
    state = "active";
  }
  function reveal() {
    const target = document.getElementById(location.hash.slice(1));
    if (!target) return;
    const section = target.closest("[data-bid-group]");
    if (!section) return;
    reset();
    state = section.dataset.bidGroup;
    render();
    requestAnimationFrame(() => {
      target.scrollIntoView({block:"start", behavior:"instant"});
      if (target.classList.contains("bid-card")) target.focus({preventScroll:true});
    });
  }
  function refresh() {
    const now = Date.now();
    let moved = false;
    for (const {card} of rows) {
      const data = card.dataset;
      if (!["open","follow","check"].includes(data.bidState)) continue;
      const passed = Date.parse(data.ends) <= now;
      const first = Date.parse(data.starts) <= now;
      if (first) one(".early", card)?.classList.add("has-ended");
      const stateNow = passed ? "closed" : first && data.required === "1" ? "follow" : data.bidState;
      if (stateNow === data.bidState) {
        if (first && !root && one("[data-fallback-due]", card)) {
          const early = one(".soon", card);
          if (early) early.hidden = true;
          one("[data-fallback-due]", card).hidden = false;
        }
        continue;
      }
      data.bidState = stateNow;
      if (root) {
        one(".proc-list", groups[stateNow]).prepend(card);
        if (passed) {
          one("[data-bid-cal]", card)?.setAttribute("hidden","");
          const past = document.createElement("span");
          past.className = "past-label";
          past.textContent = one(".due-part",card) ? "手続き期限を経過" : "掲載履歴";
          one(".bid-dates", card).prepend(past);
          all(".due-part", card).forEach(d => d.classList.add("has-ended"));
        }
        moved = true;
      } else {
        card.hidden = true;
      }
    }
    if (preview) {
      const upcoming = rows.filter(r => r.card.dataset.bidState === "open");
      const date = ({card}) => {
        const time = all(".due-part time", card).find(el => !el.closest("[hidden]:not(article)"));
        const d = time?.dateTime || card.dataset.ends;
        return Date.parse(d.length === 10 ? d + "T00:00:00+09:00" : d);
      };
      upcoming.sort((a,b) => date(a) - date(b));
      const visible = upcoming.slice(0, 4);
      for (const {card} of rows) card.hidden = !visible.some(r => r.card === card);
      for (const [index, {card}] of visible.entries()) {
        if (preview.children[index] !== card) preview.insertBefore(card, preview.children[index]);
      }
      all("[data-open-count]").forEach(n => { n.textContent = upcoming.length; });
      one("[data-bid-passed]").hidden = upcoming.length > 0;
    }
    if (moved) render();
  }
  if (root) {
    query.addEventListener("input", render);
    [issuer, field].forEach(s => s.addEventListener("change", render));
    buttons.forEach(b => b.addEventListener("click", () => { state = b.dataset.status; render(); }));
    all("[data-bid-reset]").forEach(b => b.addEventListener("click", () => { reset(); render(); query.focus(); }));
    one("[data-show-archive]").addEventListener("click", () => { state = "all"; render(); feedback.scrollIntoView({block:"nearest"}); });
    all("[data-bid-cal]").forEach(a => a.addEventListener("click", () => track("bid_calendar")));
    all("[data-bid-link]").forEach(a => a.addEventListener("click", () => track("bid_source")));
    window.addEventListener("hashchange", reveal);
    render();
  }
  refresh();
  if (root) reveal();
  window.addEventListener("pageshow", refresh);
  document.addEventListener("visibilitychange", refresh);
  setInterval(refresh, 15000);
})();
