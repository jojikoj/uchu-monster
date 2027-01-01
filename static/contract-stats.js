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
  const fiscal=one("[data-fiscal-select]");
  const fullYear=()=>{
    all("[data-fiscal-view]").forEach(table=>{
      table.hidden = table.dataset.fiscalView!==fiscal.value;
    });
  };
  fiscal.addEventListener("change",fullYear);
  fullYear();
  const job=one("[data-work-choice]"), span=one("[data-work-span]"), back=one("[data-work-back]");
  function workTable(focus=false) {
    const key=span.value+"-"+job.value;
    for (const table of all("[data-work-view]")) {
      table.hidden = table.dataset.workView !== key;
      if (!table.hidden) one("[data-work-read]").textContent=table.caption.textContent;
    }
    back.hidden=job.value==="all";
    if (focus) {
      job.focus({preventScroll:true});
      one("#work").scrollIntoView({block:"start"});
    }
  }
  for (const b of all("[data-work-show]")) b.addEventListener("click",()=>{
    job.value=b.dataset.workShow; workTable(true);
  });
  for (const c of [job,span]) c.addEventListener("change",()=>workTable());
  back.addEventListener("click",()=>{job.value="all"; workTable(true);});
  workTable();
  window.addEventListener("pageshow", () => {change(periods[0]);fullYear();workTable();});
  function printTable(mode) {
    document.documentElement.classList.toggle("print-fiscal",mode==="fiscal");
    document.documentElement.classList.toggle("print-work",mode==="work");
    window.print();
  }
  one("[data-stats-print]").addEventListener("click",()=>printTable("periods"));
  one("[data-fiscal-print]").addEventListener("click",()=>printTable("fiscal"));
  one("[data-work-print]").addEventListener("click",()=>printTable("work"));
  window.addEventListener("afterprint",()=>document.documentElement.classList.remove("print-fiscal","print-work"));
})();
