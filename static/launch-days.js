/* 取得した予定を日本時間の日付で再集計。開いたまま日付が変わっても同じ基準を使う。 */
(() => {
  "use strict";
  const {one, all, el} = Uchu;
  const panel = one("[data-current-flights]");
  const cards = all(".launch-card[data-day]");
  const raw = one("#day-counts");
  const entries = raw ? JSON.parse(raw.textContent) : cards.map(c => ({
    date:c.dataset.day, result:!!c.closest('[data-flight-section="result"]')
  }));
  const dayMs = 86400000;
  const shifted = () => Math.floor((Date.now() + 9 * 3600000) / dayMs);
  const iso = d => new Date(d * dayMs).toISOString().slice(0, 10);
  const weekDay = d => "日月火水木金土"[new Date(d * dayMs).getUTCDay()];
  function label(d, full) {
    const t = new Date(d * dayMs), m = t.getUTCMonth() + 1, n = t.getUTCDate();
    const day = full ? t.getUTCFullYear() + "年" + m + "月" + n + "日" : m + "/" + n;
    return day + "（" + weekDay(d) + "）";
  }
  function makeRow(card) {
    const row = el("div", "", "daily-launch"), data = card.dataset;
    row.dataset.dailyId = card.id;
    const link = el("a"), name = el("span", data.flightName + " ");
    link.href = "#" + card.id;
    name.append(el("span", "／ " + data.mission, "day-cargo"), " →");
    link.append(el("b", data.time), name);
    const meta = el("div", "", "daily-detail");
    meta.append(el("span", data.state + (data.place ? "　" + data.place : "")));
    if (data.window) meta.append(el("span", "時間帯 " + data.window));
    const links = el("div", "", "daily-links");
    for (const q of ["[data-official]", "[data-source]", "[data-flight-ics]"]) {
      const a = one(q, card);
      if (a) {
        const copy = a.cloneNode(true);
        if (copy.hasAttribute("download")) copy.dataset.dailyIcs = "";
        links.append(copy);
      }
    }
    row.append(link, meta, links);
    return row;
  }
  let lastDay = null;
  function setDate(today) {
    const day = iso(today);
    one("[data-local-today]").textContent = label(today, true);
    const count = date => entries.filter(e => e.date === date).length;
    if (raw) {
      one("[data-daily-count]").textContent = count(day);
      one("[data-week-count]").textContent = entries.filter(e =>
        !e.result && e.date >= day && e.date < iso(today + 7)).length;
      for (const card of cards) card.hidden = card.dataset.day < day || card.dataset.day >= iso(today + 7);
      return;
    }
    if (!panel || panel.dataset.currentFlights === day) return;
    const list = one("[data-today-summary]");
    const rows = cards.filter(c => c.dataset.day === day).map(makeRow);
    list.replaceChildren(...rows);
    if (!rows.length) list.append(el("p", "取得したデータに、今日付の予定や結果はありません。"));
    panel.dataset.currentFlights = day;
    all("[data-pick-date]").forEach((b, i) => {
      const date = iso(today + i);
      b.dataset.pickDate = date;
      one("span", b).textContent = label(today + i, false);
      one("b", b).textContent = count(date) + "件";
      b.setAttribute("aria-pressed", String(one("[data-flight-date]").value === date));
    });
    panel.dispatchEvent(new Event("flight-day-change"));
  }
  function checkTime() {
    const today = shifted();
    if (today !== lastDay) { setDate(today); lastDay = today; }
    const now = Date.now();
    for (const card of cards) {
      if (!card.dataset.target) continue;
      const passed = card.dataset.until ? now > Date.parse(card.dataset.until) : now >= Date.parse(card.dataset.target);
      const waiting = one("[data-waiting]", card);
      if (waiting) waiting.hidden = !passed;
      const download = one("[data-flight-ics]", card);
      if (download) download.hidden = passed;
    }
    for (const row of all("[data-daily-id]")) {
      const card = document.getElementById(row.dataset.dailyId);
      const mark = card && one("[data-waiting]", card);
      const save = one("[data-daily-ics]", row);
      if (save) save.hidden = !!mark && !mark.hidden;
      let notice = one("[data-day-wait]", row);
      if (mark && !mark.hidden && !notice) {
        notice = el("span", mark.textContent);
        notice.dataset.dayWait = "";
        one(".daily-detail", row).append(notice);
      }
      if (notice) notice.hidden = !mark || mark.hidden;
    }
  }
  checkTime();
  addEventListener("pageshow", checkTime);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) checkTime(); });
  setInterval(() => { if (!document.hidden) checkTime(); }, 30000);
})();
