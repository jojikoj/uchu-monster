/* 掲載範囲を変えず、地図の指標・表示地域・比較条件を切り替える。 */
(() => {
  "use strict";
  const {one, all} = Uchu;
  const root=one("[data-regions]");
  if (!root) return;
  const tiles=all("[data-open-pref]",root), measures=all("[data-measure]",root);
  const panels=all("[data-pref]",root), selector=one("[data-pick-area]",root);
  const sort=one("[data-sort-area]",root), body=one(".region-table tbody",root);
  const rows=all("[data-row-pref]",body), checks=all("[data-choose-pref]",body);
  const only=one("[data-only-picks]",root), empty=one("[data-empty-picks]",root);
  const buttons=all("[data-compare-pref]",root), status=one("[data-compare-status]",root);
  const picks=new Set();
  let metric="orders", current="";
  function measure(value) {
    const active=measures.find(b=>b.dataset.measure===value);
    if (!active) return;
    metric=value;
    measures.forEach(b=>b.setAttribute("aria-pressed",String(b===active)));
    all("[data-reading]",root).forEach(p=>p.hidden=p.dataset.reading!==metric);
    tiles.forEach(a=>{
      all("[data-stat]",a).forEach(s=>{
        s.hidden=s.dataset.stat!==metric;
        if (!s.hidden) {
          a.dataset.tone=s.dataset.tone;
          one("[data-area-hint]",a).textContent="（"+a.dataset.title+"の"+active.textContent+"）";
        }
      });
    });
  }
  function choose(id) {
    const selected=panels.find(s=>s.id===id);
    if (!selected) return;
    current=id;
    selector.value=id;
    panels.forEach(s=>s.hidden=s!==selected);
    tiles.forEach(a=>{
      if (a.dataset.openPref===id) a.setAttribute("aria-current","true");
      else a.removeAttribute("aria-current");
    });
    if (window.UchuPins && !one("[data-pin]",selected))
      UchuPins.addButton(one("[data-pin-target]",selected),location.pathname+"#"+id,one("h2",selected).textContent);
  }
  function compare() {
    const n=picks.size;
    only.disabled=empty.disabled=!n;
    if (!n) only.checked=false;
    checks.forEach(el=>el.checked=picks.has(el.dataset.choosePref));
    buttons.forEach(el=>{
      const yes=picks.has(el.dataset.comparePref);
      el.textContent=yes?"比較表から外す":"比較する";
      el.setAttribute("aria-pressed",String(yes));
    });
    const featured=one(".pref-picked",root);
    all("[data-show-pref]",featured).forEach(el=>el.hidden=!picks.has(el.dataset.showPref));
    featured.hidden=!only.checked || n>8 || !one("[data-show-pref]:not([hidden])",featured);
    const order=sort.value;
    const sorted=rows.slice();
    if (order!=="initial") sorted.sort((a,b)=>Number(b.dataset[order])-Number(a.dataset[order]));
    sorted.forEach(r=>{
      r.hidden=only.checked&&!picks.has(r.dataset.rowPref);
      r.classList.toggle("picked",picks.has(r.dataset.rowPref));
    });
    if (sorted.some((r,i)=>body.children[i]!==r)) body.replaceChildren(...sorted);
    status.textContent=n ? n+"地域を選択　"+tiles.filter(a=>picks.has(a.dataset.openPref)).map(a=>a.dataset.title).join("・")
      : "比較したい地域を選ぶと絞り込めます。";
  }
  const backKey="uchu.regions.back.v1";
  function remember(exit=false) {
    const regions={hash:location.hash,current,metric,picks:Array.from(picks),sort:sort.value,only:only.checked,groups:all(".project-group",root).map(d=>d.open),y:scrollY,at:Date.now()};
    if (exit===true) {
      try {sessionStorage.setItem(backKey,JSON.stringify(regions));} catch {}
    }
    try {history.replaceState({...history.state,regions},"");} catch (e) {if (e.name!=="SecurityError") throw e;}
  }
  function focusOn(t) {
    if (!t) return;
    t.focus({preventScroll:true});
    t.scrollIntoView({block:"start",behavior:"instant"});
  }
  function show(id) {
    choose(id);
    if (id) focusOn(document.getElementById(id));
  }
  function visit(id) {
    // 同じ地図で地域を連続して選ぶ間、各選択につき履歴の操作は1回に抑える。
    // 比較表・外部ページへ移るときだけ復帰位置を保存する。
    if (location.hash!=="#"+id) {
      try { history.pushState(null,"","#"+id); }
      catch (err) {
        if (err.name!=="SecurityError") throw err;
        location.hash=id;
      }
    }
    show(id);
  }
  function restore(fromPage=false) {
    const key=location.hash.slice(1);
    let saved=history.state?.regions;
    if (fromPage===true) {
      try {
        const copy=JSON.parse(sessionStorage.getItem(backKey)||"null");
        sessionStorage.removeItem(backKey);
        if (!saved && copy && performance.getEntriesByType("navigation")[0]?.type==="back_forward" &&
            Date.now()-copy.at<900000) saved=copy;
      } catch {}
    }
    if (saved && saved.hash===location.hash && Array.isArray(saved.picks) &&
        panels.some(el=>el.id===saved.current) && Number.isFinite(saved.y)) {
      picks.clear();
      saved.picks.forEach(k=>picks.add(k));
      sort.value=saved.sort;
      only.checked=saved.only;
      if (Array.isArray(saved.groups))
        all(".project-group",root).forEach((d,i)=>d.open=!!saved.groups[i]);
      measure(saved.metric);
      choose(saved.current);
      compare();
      requestAnimationFrame(()=>scrollTo({top:saved.y,behavior:"instant"}));
    } else {
      choose(panels.some(p=>p.id===key)?key:current||panels[0].id);
      compare();
      if (key) show(key);
      if (!panels.some(p=>p.id===key)) selector.value="";
    }
  }
  measures.forEach(b=>b.addEventListener("click",()=>{measure(b.dataset.measure);remember();}));
  selector.addEventListener("change",()=>{if (selector.value) visit(selector.value);});
  sort.addEventListener("change",()=>{compare();remember();});
  only.addEventListener("change",()=>{compare();remember();});
  empty.addEventListener("click",()=>{
    picks.clear();compare();
    sort.focus({preventScroll:true});
    remember();
  });
  checks.forEach(el=>el.addEventListener("change",()=>{
    const id=el.dataset.choosePref;
    if (el.checked) picks.add(id); else picks.delete(id);
    compare();
    if (el.closest("tr").hidden) only.focus({preventScroll:true});
    remember();
  }));
  buttons.forEach(b=>b.addEventListener("click",()=>{
    const id=b.dataset.comparePref;
    if (picks.has(id)) picks.delete(id); else picks.add(id);
    only.checked=!!picks.size;
    compare();remember();
    if (picks.size) visit("compare");
  }));
  ["areas","projects","compare","method"].forEach(k=>document.getElementById(k).tabIndex=-1);
  document.addEventListener("click",e=>{
    const a=e.target.closest("a[href]");
    if (!a || e.button || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.defaultPrevented) return;
    if (a.download || a.target || !a.hash || a.origin!==location.origin || a.pathname!==location.pathname) {
      remember(true);return;
    }
    const target=document.getElementById(a.hash.slice(1));
    if (!target || !root.contains(target)) return;
    if (a.closest(".project-group")) remember();
    e.preventDefault();visit(target.id);
  });
  window.addEventListener("hashchange",restore);
  window.addEventListener("pagehide",()=>remember(true));
  window.addEventListener("pageshow",e=>{if (e.persisted) restore(true);});
  measure(metric);
  restore(true);
  window.addEventListener("DOMContentLoaded",()=>{
    const value=selector.value;
    choose(current);selector.value=value;
  },{once:true});
})();
