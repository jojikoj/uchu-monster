/* 集計表と分布表の期間を揃える。HTMLに含む確定値を参照し、中央値を再平均しない。 */
(() => {
  "use strict";
  const {one, all} = Uchu;
  const periods = all("[data-stats-period]");
  function change(select) {
    const current = select.value;
    for (const p of periods) p.value = current;
    for (const d of all("[data-stats-summary]")) d.hidden = current !== d.dataset.statsSummary;
    for (const d of all("[data-stats-bands]")) d.hidden = current !== d.dataset.statsBands;
    const label = select.selectedOptions[0].textContent;
    one("[data-stats-label]").textContent = label;
    one("[data-stats-read]").textContent = "中央値と金額帯の表を" + label + "の集計に切り替えました。";
  }
  for (const p of periods) p.addEventListener("change", () => change(p));
  window.addEventListener("pageshow", () => change(periods[0]));
  one("[data-stats-print]").addEventListener("click", () => window.print());
})();
