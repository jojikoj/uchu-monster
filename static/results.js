/* 公表分全体の集計と、編集部が抜粋した事例は母数を混ぜない。 */
(() => {
  "use strict";
  const {one, all, searchKey, terms, match} = Uchu;
  const period = one("[data-period]");
  const bars = all("[data-bar]"), amounts = all("[data-bar-count]");
  function updateGraph() {
    const {total, median, bands} = period.selectedOptions[0].dataset;
    const counts = bands.split(",").map(Number);
    const max = Math.max(...counts, 1);
    for (const [i,n] of counts.entries()) {
      bars[i].style.width = (100*n/max) + "%";
      amounts[i].textContent = n;
    }
    one("[data-observed]").textContent = total + "行";
    one("[data-median-value]").textContent = Number(median).toLocaleString("ja-JP") + "円";
    one("[data-period-label]").textContent = period.value === "all" ? "4〜10月" : period.value + "月";
  }
  period.addEventListener("change", updateGraph);
  updateGraph();
  const q = one("[data-award-q]"), band = one("[data-award-band]"), sort = one("[data-award-sort]");
  const month = one("[data-award-month]");
  const list = one(".record-list"), rows = all(".record", list).map((card, index) => ({
    card, index, key:searchKey(card.textContent + " " + card.dataset.price + " " + card.id.split("-")[1]),
    price:Number(card.dataset.price)
  }));
  const chips = all("[data-award-cat]"), more = one("[data-award-more]"), every = one("[data-award-all]");
  const page = 10;
  let cat = "", limit = page;
  function render() {
    const words = terms(q.value);
    const hits = rows.filter(({card, key}) => (!cat || card.dataset.cat === cat) &&
      (!band.value || band.value === card.dataset.band) && (!month.value || month.value === card.dataset.month) && match(key, words));
    if (sort.value) hits.sort((a,b) => (a.price - b.price) * (sort.value === "small" ? 1 : -1) || a.index - b.index);
    const visible = hits.slice(0, limit);
    for (const item of rows) item.card.hidden = !visible.includes(item);
    for (const [i, {card}] of visible.entries()) {
      if (list.children[i] !== card) list.insertBefore(card, list.children[i]);
    }
    for (const chip of chips) chip.setAttribute("aria-pressed", String(cat === chip.dataset.awardCat));
    one("[data-award-count]").textContent = hits.length + "例" + (hits.length > limit ? "中 " + limit + "例を表示" : "を表示");
    one("[data-award-empty]").hidden = !!hits.length;
    more.hidden = every.hidden = hits.length <= limit;
    more.textContent = "次の" + Math.max(0, Math.min(page, hits.length - limit)) + "例を表示";
    return visible;
  }
  function clear() { q.value = sort.value = band.value = month.value = cat = ""; limit = page; }
  function filter() { limit = page; render(); }
  for (const chip of chips) chip.addEventListener("click", () => { cat = chip.dataset.awardCat; filter(); });
  q.addEventListener("input", filter);
  for (const select of [sort, band, month]) select.addEventListener("change", filter);
  one("[data-award-reset]").addEventListener("click", () => { clear(); render(); q.focus(); });
  for (const button of [more,every]) button.addEventListener("click", () => {
    const start = limit;
    limit = button === more ? limit + page : rows.length;
    const next = render()[start]?.card;
    if (next) { next.focus({preventScroll:true}); next.scrollIntoView({block:"start"}); }
  });
  function reveal() {
    const item = rows.find(x => x.card.id === location.hash.slice(1));
    if (item && item.card.hidden) { clear(); limit = Math.max(page, (Math.floor(item.index / page) + 1) * page); }
    render();
    if (item) requestAnimationFrame(() => {
      item.card.focus({preventScroll:true});
      item.card.scrollIntoView({block:"center", behavior:"instant"});
    });
  }
  window.addEventListener("hashchange", reveal);
  render();
  reveal();
})();
