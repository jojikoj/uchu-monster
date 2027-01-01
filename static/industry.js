/* 分野別の取引例と市場の比較。選択中の分野をURLで共有できる。 */
(() => {
  "use strict";
  const {one,all,track}=Uchu;
  const sections=all("[data-sector]");
  if (!sections.length) return;
  // 年度表や別分野から戻ったときに、見ていた図と分野を復元する。
  function remember() {
    const industry={hash:location.hash,sector:sections.find(s=>!s.hidden)?.id,
      y:scrollY,table:one(".sales-detail").open};
    history.replaceState({...history.state,industry},"");
  }
  function route() {
    const key=location.hash.slice(1);
    const state=history.state?.industry;
    const saved=state && state.hash===location.hash;
    const matching=sections.find(s=>s.id===key);
    const row=/^sales-\d{4}$/.test(key) && document.getElementById(key);
    const active=matching || (saved && sections.find(s=>s.id===state.sector)) ||
      (key && sections.find(s=>!s.hidden)) || sections[0];
    sections.forEach(s=>s.hidden=s!==active);
    all("[data-select-sector]").forEach(a=>{
      if (a.dataset.selectSector===active.id) a.setAttribute("aria-current","true");
      else a.removeAttribute("aria-current");
    });
    if (saved) {
      one(".sales-detail").open=state.table;
      requestAnimationFrame(()=>scrollTo({top:state.y,behavior:"instant"}));
    } else if (row) {
      one(".sales-detail").open=true;
      row.focus({preventScroll:true});
      row.scrollIntoView({block:"nearest"});
    } else if (matching) {
      matching.focus({preventScroll:true});
      matching.scrollIntoView({block:"start"});
      track("industry_sector",{content_type:active.id});
    }
  }
  document.addEventListener("click",e=>{
    const a=e.target.closest("a[href]");
    if (a && !e.defaultPrevented && !e.button && !e.ctrlKey && !e.metaKey &&
        !e.altKey && !e.shiftKey && !a.download && !a.target) remember();
  }, true);
  window.addEventListener("pagehide",remember);
  window.addEventListener("hashchange",route);
  route();
  all("[data-sales]").forEach(b=>b.addEventListener("click",()=>{
    const shares=b.dataset.sales==="share";
    one("[data-sales-chart]").classList.toggle("by-share",shares);
    one("[data-sales-unit]").textContent=shares?"（構成比）":"（億円）";
    one("[data-sales-note]").textContent=shares
      ?"各年度の合計を100%として表示。右端はソフトウェアの割合です。年度を選ぶと内訳の表に移ります。"
      :"棒の長さは年度ごとの売上高です。年度を選ぶと金額と構成比の表に移ります。";
    all("[data-sales]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));
    all(".sales-plot>b").forEach(x=>x.hidden=shares);
    all(".share-values").forEach(x=>x.hidden=!shares);
    track("market_view",{content_type:b.dataset.sales});
  }));
  all(".sales-plot[href]").forEach(a=>a.addEventListener("click",()=>{
    one(".sales-detail").open=true;
  }));
})();
