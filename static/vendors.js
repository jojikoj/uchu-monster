/* 契約先別の比較。年度と金額は各契約から再計算し、明細へのリンクには期間と公表済みの仕事区分だけを付ける。 */
(() => {
  "use strict";
  const {one, all, searchKey, terms, match}=Uchu, root=one("[data-vendors]");
  if (!root) return;
  const q=one("[data-party-input]"), job=one("[data-party-job]"), span=one("[data-party-scope]");
  const freq=one("[data-party-frequency]"), order=one("[data-party-order]"), controls=[q,job,span,freq,order];
  const box=one("[data-party-list]"), count=one("[data-party-count]"), more=one("[data-party-more]");
  const show=one("[data-party-all]"), page=24, fmt=v=>v.toLocaleString("ja-JP");
  const rows=all(".vendor-row",root).map(card=>{
    const title=one("h3",card).textContent, key=searchKey([title,one(".vendor-title p:not(.name-caveat)",card)?.textContent||"",card.dataset.alias].join(" "));
    return {card,title,key,entries:JSON.parse(card.dataset.purchases)};
  });
  const byId=new Map(rows.map(r=>[r.card.id,r])), collator=new Intl.Collator("ja",{numeric:true});
  let limit=page,selected=null, matches=[];
  function record(row,jobIndex,scope) {
    const annual=[0,0,0,0,0], types=new Map(), prices=[];
    let first;
    for (const [year,type,price,common,index] of row.entries) {
      if (jobIndex>=0 && type!==jobIndex) continue;
      if (scope==="fiscal" && year===4 || scope==="common" && !common) continue;
      first ??= index;
      annual[year]++;
      types.set(type,(types.get(type)||0)+1);
      prices.push(price);
    }
    if (!prices.length) return;
    const years=annual.filter(Boolean).length;
    if (freq.value==="once" && years!==1 || freq.value==="repeat" && years<2 ||
        freq.value==="every" && years!==(scope==="fiscal"?4:5)) return;
    const most=Array.from(types).sort((a,b)=>b[1]-a[1])[0][0], n=prices.length;
    prices.sort((a,b)=>a-b);
    const mid=(prices[Math.floor((n-1)/2)]+prices[Math.floor(n/2)])/2;
    return {row,annual,years,n,mid,most,first};
  }
  function updateCard(r) {
    const {card,title}=r.row;
    one("[data-main-job]",card).textContent=job.options[r.most+1].textContent;
    const grid=one(".vendor-years",card);
    Array.from(grid.children).forEach((cell,i)=>{
      const excluded=i===4 && span.value==="fiscal";
      cell.classList.toggle("blank",excluded || !r.annual[i]);
      one("b",cell).textContent=excluded?"—":r.annual[i];
      cell.setAttribute("aria-label",(2022+i)+"年度 "+(excluded?"対象外":r.annual[i]+"行"));
    });
    one(".vendor-price b",card).textContent=fmt(r.mid)+"円";
    const a=one(".vendor-target a",card), params=new URLSearchParams();
    if (span.value) params.set("scope",span.value);
    if (job.value) params.set("job",job.value);
    a.search=params.toString();
    a.textContent=r.n+"行 →";
    a.setAttribute("aria-label",title+"の契約明細 "+r.n+"行へ");
    window.UchuPins?.addButton(a.parentNode,location.pathname+"#"+card.id,title+"｜JAXAの契約先",true);
  }
  function render(n=page) {
    limit=n;
    const words=terms(q.value), jobIndex=job.selectedIndex-1;
    matches=[];
    for (const row of rows) {
      if (selected && row!==selected || !match(row.key,words)) continue;
      const v=record(row,jobIndex,span.value);
      if (v) matches.push(v);
    }
    const mode=order.value;
    matches.sort((a,b)=>{
      if (mode==="alpha") return collator.compare(a.row.title,b.row.title) || a.first-b.first;
      if (mode==="count") return b.n-a.n || a.first-b.first;
      if (mode==="years") return b.years-a.years || a.first-b.first;
      return a.first-b.first;
    });
    const visible=matches.slice(0,n), frag=document.createDocumentFragment(), set=new Set(visible.map(r=>r.row));
    for (const r of rows) {
      const hidden=!set.has(r);
      if (r.card.hidden!==hidden) r.card.hidden=hidden;
    }
    for (const r of visible) {
      updateCard(r);
      frag.append(r.row.card);
    }
    box.prepend(frag);
    more.hidden=show.hidden=limit>=matches.length;
    if (!more.hidden) more.textContent="次の"+Math.min(page,matches.length-n)+"名義を表示 ↓";
    one("[data-party-empty]").hidden=matches.length>0;
    count.textContent=fmt(matches.length)+"名義　"+fmt(matches.reduce((sum,r)=>sum+r.n,0))+"行";
    const period=span.value==="fiscal"?"各年度の通年。2026年度は対象外です。":span.value==="common"
      ?"各年4月1日〜10月30日だけを集計しています。":"2026年度は10月30日までの速報です。";
    one("[data-party-detail]").textContent=(selected?"選んだ名義だけを表示しています。条件をクリアすると一覧に戻ります。":
      "該当する名義のうち"+fmt(visible.length)+"名義を表示。")+period+
      " 年別の数字は契約の行数です。0はこの範囲で該当なし。中央値は選択中の仕事と期間から算出しています。";
  }
  function reset() {
    selected=null; q.value=job.value=span.value=freq.value="";order.value="recent";
  }
  function unpin(){
    if(location.hash || history.state?.partners) history.replaceState(null,"",location.pathname);
    selected=null;
  }
  function reveal() {
    const target=byId.get(location.hash.slice(1));
    if (target) {
      reset(); selected=target; render();
      requestAnimationFrame(()=>{count.focus({preventScroll:true});count.scrollIntoView({block:"start",behavior:"instant"});});
    } else if (!location.hash && selected) {reset();render();}
  }
  // 一部のブラウザは、ページを再生成して戻るとhistory.stateを復元しない。
  // 退避は現在のタブ一件のみ。次の表示で削除し、15分を過ぎた条件は使わない。
  const cacheKey="uchu.vendor.back.v1";
  function remember() {
    const partners={filters:controls.map(c=>c.value),hash:location.hash,limit,y:scrollY,at:Date.now()};
    try { sessionStorage.setItem(cacheKey,JSON.stringify(partners)); } catch {}
    try { history.replaceState({...history.state,partners},""); }
    catch (err) {if (err.name!=="SecurityError") throw err;}
  }
  function resume(allowCache=false) {
    let d=history.state?.partners;
    if (allowCache) {
      try {
        const copy=JSON.parse(sessionStorage.getItem(cacheKey)||"null");
        sessionStorage.removeItem(cacheKey);
        if (!d && copy && performance.getEntriesByType("navigation")[0]?.type==="back_forward" &&
            Date.now()-copy.at<900000) d=copy;
      } catch {}
    }
    if (d && d.hash===location.hash && Array.isArray(d.filters) && d.filters.length===controls.length && Number.isInteger(d.limit)) {
      controls.forEach((c,i)=>{c.value=d.filters[i];if(c.selectedIndex<0)c.selectedIndex=0;});
      selected=byId.get(d.hash.slice(1)) || null;
      render(d.limit);
      requestAnimationFrame(()=>scrollTo({top:d.y,behavior:"instant"}));
    } else if (byId.has(location.hash.slice(1))) reveal();
    else render();
  }
  for (const c of controls) c.addEventListener(c===q?"input":"change",()=>{unpin();render();});
  for (const b of all("[data-party-reset]")) b.addEventListener("click",()=>{unpin();reset();render();q.focus();});
  for (const a of all("[data-show-job]")) a.addEventListener("click",e=>{
    if (e.altKey||e.ctrlKey||e.metaKey||e.shiftKey) return;
    e.preventDefault(); unpin(); reset();
    span.value="fiscal";job.value=a.dataset.showJob;render();
    job.focus({preventScroll:true});one("#find").scrollIntoView({block:"start"});
  });
  function extend(n) {
    const item=matches[limit];
    render(n);
    if(item){item.row.card.focus({preventScroll:true});item.row.card.scrollIntoView({block:"start"});}
  }
  more.addEventListener("click",()=>extend(limit+page));
  show.addEventListener("click",()=>extend(rows.length));
  window.addEventListener("pagehide",remember);
  window.addEventListener("hashchange",()=>{ if (history.state?.partners) resume(); else reveal(); });
  window.addEventListener("pageshow",e=>{if(e.persisted)resume(true);});
  document.addEventListener("DOMContentLoaded",()=>resume(true),{once:true});
})();
