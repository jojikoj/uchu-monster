/* 調査中の公開ページを端末内でまとめる。リストには検索語・連絡内容・比較メモを含めない。 */
(() => {
  "use strict";
  const {one, all, el, menu, hideSearch, loadIndex} = window.Uchu;
  const sheet=one(".pin-sheet"), list=one("[data-pins-list]"), report=one("[data-pins-status]");
  const exportBtn=one("[data-pins-export]"), pageBtn=one("[data-save-page]"), reply=one("[data-pin-reply]");
  const store="uchu.saved.v1";
  const icon=one("#pin-icon").content;
  const path=location.pathname, h1=one("main h1")?.textContent.trim() || document.title;
  const allowed = s => typeof s==="string" && /^\/(?:[a-z0-9_-]+\/)*(?:#[a-z0-9_-]+)?$/i.test(s);
  const day=()=>new Date(Date.now()+9*3600000).toISOString().slice(0,10);
  let local=true, current=null, timer;
  function read() {
    try {
      const data=JSON.parse(localStorage.getItem(store)||"[]");
      if (!Array.isArray(data)) return new Map();
      return new Map(data.filter(p=>allowed(p?.path) && typeof p.name==="string" &&
        /^\d{4}-\d{2}-\d{2}$/.test(p.date)).map(p=>[p.path,p]));
    } catch { local=false;return new Map(); }
  }
  let pins=read();
  function announce(text) {
    if (sheet.open) return;
    if (one(".search-sheet[open]")) {
      const status=one(".search-report [role=status]");
      if (status) status.textContent=text;
      return;
    }
    reply.textContent=text;reply.hidden=false;
    clearTimeout(timer);timer=setTimeout(()=>reply.hidden=true,2800);
  }
  function syncButton(btn) {
    const yes=pins.has(btn.dataset.pin);
    btn.setAttribute("aria-pressed",String(yes));
    btn.setAttribute("aria-label",btn.dataset.pinName+(yes?"を調査リストから外す":"を調査リストに保存"));
    btn.title=yes?"調査リストから外す":"調査リストに保存";
    const label=one("span",btn);
    if (label) label.textContent=yes?"保存済み":"リストに保存";
  }
  function sync() {
    all("[data-pin-count]").forEach(b=>b.textContent=pins.size);
    all("[data-pins-open]").forEach(b=>b.setAttribute("aria-label","調査リスト "+pins.size+"件"));
    all("[data-pin]").forEach(syncButton);
    pageBtn.hidden=!allowed(path);
    pageBtn.textContent=pins.has(path)?"このページを外す":"このページを保存";
    exportBtn.disabled=!pins.size;
    if (!local) one("[data-save-info]").textContent="保存先を使えないため、このページを離れると変更は残りません。";
  }
  function toggle(path,name) {
    if (!allowed(path)) return;
    if (local) {
      const other=read();
      if (local) pins=other;
    }
    const remove=pins.has(path);
    if (remove) pins.delete(path);
    else pins.set(path,{path,name:name.trim().slice(0,220),date:day()});
    try {
      if (local) localStorage.setItem(store,JSON.stringify(Array.from(pins.values())));
    } catch { local=false; }
    sync();
    if (sheet.open) render();
    const message=remove?"リストから外しました":"調査リストに保存しました（"+pins.size+"件）";
    announce(local?message:"このページ内だけで変更しました。ブラウザの保存先が使えません。");
  }
  function addButton(parent,path,name,compact=false) {
    if (!parent || !allowed(path) || !name || one("[data-pin]",parent)) return;
    const b=el("button","","keep-item");
    b.type="button";
    b.dataset.pin=path;
    b.dataset.pinName=name;
    b.append(icon.cloneNode(true));
    if (!compact) b.append(el("span"));
    else b.classList.add("keep-compact");
    syncButton(b);
    parent.append(b);
  }
  window.UchuPins={addButton};
  document.addEventListener("click",event=>{
    const b=event.target.closest("button[data-pin]");
    if (b) toggle(b.dataset.pin,b.dataset.pinName);
  });
  function attach(card) {
    if (one("[data-pin]",card)) return;
    const title=one(".company-name, .proc-name, h2, h3, h4",card)?.textContent.trim();
    if (!title) return;
    let place=one("[data-pin-target]",card) || one(".company-links, .lab-actions, .need-actions, .bid-links, .match-links, .record-total, .work-links, .deal-links",card);
    if (card.classList.contains("deal") && !place) {
      place=el("div","","deal-links");card.append(place);
    }
    let item=card.dataset.canonicalItem || path+"#"+card.id;
    if (card.matches(".company-card:not(.product-card):not(.lab-card)")) item="/kigyo/#"+card.id;
    if (card.classList.contains("bid-card")) item="/nyusatsu/#"+card.id;
    addButton(place,item,title);
  }
  all("main article[data-report-item], main article.company-card[id], main article.need[id], main article.record[id], .match-panel[id], article.bid-card[id]:not(.compact-bid), [data-research-item]:not(.deal)").forEach(attach);
  const feed=one("[data-research=contracts]");
  if (feed) {
    const draw=()=>all(".deal:not([hidden])",feed).forEach(attach);
    draw();
    feed.addEventListener("research:change",draw);
  }
  if (path.startsWith("/guide/")) addButton(one(".reading .byline"),path,h1);
  function entries() {
    return Array.from(pins.values()).reverse().map(saved=>{
      const record=current?.get(saved.path);
      const timedOut=record?.expires && record.expires<=Date.now();
      const former=current && !record && saved.path.includes("#");
      const state=timedOut?"記載の期限・日付を経過":former?"現行の索引外。掲載元を再確認":"";
      const link=former?saved.path.split("#")[0]:saved.path;
      return {...saved,name:record?.name||saved.name,link,type:record?.type||"ページ",
        detail:record?.detail||"",state};
    });
  }
  function render() {
    list.replaceChildren();
    report.textContent=pins.size?(pins.size+"件　／　保存した順"):"まだ保存した項目はありません。各項目の「リストに保存」や検索結果のしおりを使えます。";
    if (!current && pins.size) report.textContent+="　日付・掲載状況は各ページでご確認ください。";
    for (const x of entries()) {
      const row=el("div","","kept-row"), a=el("a"), remove=el("button","外す","reset-link");
      a.href=x.link;
      a.append(el("small",x.type+"　／　"+x.date.replaceAll("-","/")+" 保存"),el("strong",x.name));
      if (x.detail) a.append(el("span",x.detail));
      if (x.state) a.append(el("b",x.state));
      a.addEventListener("click",()=>{
        sheet.close();
        if (a.pathname===path && a.hash && a.hash===location.hash)
          window.dispatchEvent(new Event("hashchange"));
      });
      remove.type="button";
      remove.setAttribute("aria-label",x.name+"をリストから外す");
      remove.addEventListener("click",()=>{
        const i=Array.from(list.children).indexOf(row);
        toggle(x.path,x.name);
        const buttons=all("button",list);
        (buttons[i]||buttons[i-1]||pageBtn).focus({preventScroll:true});
      });
      row.append(a,remove);list.append(row);
    }
  }
  async function open() {
    if (one(".sidebar.open")) menu(false,true);
    hideSearch();
    sheet._returnTo=document.activeElement;
    if (local) {
      const snapshot=read();
      if (local) pins=snapshot;
    }
    sync();render();
    sheet.showModal();
    one(".sheet-body",sheet).scrollTop=0;
    if (!current) {
      try {
        const rows=await loadIndex();
        current=new Map(rows.map(x=>[x.path,x]));
        // 詳細解説のある契約も、全件一覧で保存した位置を保つ。
        for (const x of rows) {
          const m=x.path.match(/^\/nyusatsu\/results\/#record-(\d+)$/);
          if (m) current.set("/nyusatsu/contracts/#contract-2026-"+m[1],x);
        }
        if (sheet.open) render();
      } catch { /* 通信できなくても保存時の見出しとリンクから使える。 */ }
    }
  }
  all("[data-pins-open]").forEach(b=>b.addEventListener("click",open));
  pageBtn.addEventListener("click",()=>toggle(path,h1));
  exportBtn.addEventListener("click",()=>{
    const data=[["分野","項目","内容","保存日","掲載状況","UCHU"]];
    for (const x of entries()) data.push([x.type,x.name,x.detail,x.date,x.state,location.origin+x.link]);
    const cell=s=>'"'+(/^[\s\u0000-\u001f]*[=+\-@＝＋－＠]/.test(s)?"'":"")+s.replaceAll('"','""')+'"';
    const blob=new Blob(["\ufeff",data.map(row=>row.map(cell).join(",")).join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"});
    const link=el("a");link.href=URL.createObjectURL(blob);link.download="uchu-list-"+day()+".csv";
    sheet.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  });
  function reconcile() {
    if (!local) return;
    const snapshot=read();
    if (local) pins=snapshot;
    sync();if (sheet.open) render();
  }
  window.addEventListener("storage",e=>{if (!e.key || e.key===store) reconcile();});
  window.addEventListener("pageshow",reconcile);
  sync();
})();
