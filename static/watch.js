/* 「保存」を選んだ検索だけ、このブラウザで前回と照合する。通知の送信やバックグラウンド取得はしない。 */
(() => {
  "use strict";
  const {one, all, el, terms, loadIndex, groupLinks, showSearch}=window.Uchu;
  const key="uchu.queries.v1", limit=8;
  const day=()=>new Date(Date.now()+9*3600000).toISOString().slice(0,10);
  const same=(item,query,expand)=>item.query===query && item.expand===expand;
  const label=item=>item.query+(item.expand?"":"（入力語だけ）");
  const total=groups=>groups.reduce((sum,[,rows])=>sum+rows.length,0);
  const records=()=>{
    try {
      const saved=JSON.parse(localStorage.getItem(key)||"[]");
      return Array.isArray(saved) ? saved.filter(x=>typeof x?.query==="string" && x.query.length<=120 &&
        terms(x.query).length && typeof x.expand==="boolean" && /^\d{4}-\d\d-\d\d$/.test(x.day) &&
        Array.isArray(x.paths) && x.paths.every(p=>typeof p==="string" && p.startsWith("/"))).slice(0,limit) : [];
    } catch {return [];}
  };
  function sync() {
    const n=records().length;
    all("[data-saved-searches]").forEach(btn=>{
      btn.textContent="保存した検索 "+n+"件";
      btn.hidden=!n;
    });
  }
  function change(note,query,expand,groups) {
    try {
      const next=records().filter(r=>!same(r,query,expand));
      if (groups) {
        if (next.length>=limit) {
          note.textContent="検索の保存は8件までです。「保存した検索」で不要な条件を削除してください。";
          return;
        }
        next.unshift({query,expand,day:day(),paths:[...new Set(groups.flatMap(([,items])=>items.map(item=>item.path)))]});
      }
      if (next.length) localStorage.setItem(key,JSON.stringify(next));
      else localStorage.removeItem(key);
    } catch {
      note.textContent="ブラウザの保存先が使えません。空き容量と設定をご確認ください。";
      return;
    }
    sync();
    showSearch(groups?query:"",expand);
  }
  function fresh(record,groups) {
    const before=new Set(record.paths);
    return groups.map(([type,rows])=>[type,rows.filter(r=>!before.has(r.path))]).filter(([,rows])=>rows.length);
  }
  function action(title,click,cls="reset-link") {
    const button=el("button",title,cls);
    button.type="button";button.addEventListener("click",click);
    return button;
  }
  function noteFor(panel) {
    const note=el("span","","watch-note"); note.setAttribute("role","status");
    panel.append(note);
    return note;
  }
  function controls(list,query,expand,groups,additions) {
    const saved=records().find(r=>same(r,query,expand));
    const panel=el("div","","watch-tools");
    const note=noteFor(panel);
    list.append(panel);
    if (!saved) {
      panel.append(action("この検索をブラウザに保存",()=>change(note,query,expand,groups),"watch-save"));
      const help=el("details");
      help.append(el("summary","何を保存？"),el("p","検索語と今の該当項目をこのブラウザに記録。次に開いたときに新しく加わった項目を確認できます。共有端末では他の人にも見えます。"));
      panel.append(help);
      return;
    }
    const diff=fresh(saved,groups);
    const n=total(diff);
    panel.classList.add("watch-on");
    panel.append(el("span",saved.day.replaceAll("-","/")+" に確認　追加 "+n+"件"));
    if (n || additions) panel.append(action(additions?"全"+total(groups)+"件を見る":"追加分を見る",()=>showSearch(query,expand,!additions)));
    if (n) panel.append(action("今回まで確認済みにする",()=>change(note,query,expand,groups)));
    panel.append(action("保存を解除",()=>change(note,query,expand)));
    return additions ? diff : undefined;
  }
  function saved(list) {
    const queries=records();
    if (!queries.length) return;
    const box=el("div","","watch-list");
    box.append(el("p","前回の確認後、検索結果に加わった項目を表示します。同じページの本文の変更は含みません。"));
    list.append(box);
    const note=noteFor(box);
    const jobs=queries.map(record=>{
      const row=el("div","","watch-query");
      const term=action(label(record),()=>showSearch(record.query,record.expand),"watch-name");
      const updates=action("照合中…",()=>showSearch(record.query,record.expand,true),"watch-count");
      updates.disabled=true;
      const remove=action("削除",()=>change(note,record.query,record.expand));
      remove.setAttribute("aria-label",label(record)+"の検索条件を削除");
      row.append(term,updates,remove);box.append(row);
      return {record,updates};
    });
    loadIndex().then(rows=>{
      if (!box.isConnected) return;
      for (const {record,updates} of jobs) {
        const groups=groupLinks(rows,terms(record.query),record.expand);
        const n=total(fresh(record,groups));
        updates.textContent=n?"追加 "+n+"件 →":"追加なし";
        updates.setAttribute("aria-label",label(record)+"の新しい項目 "+n+"件");
        updates.disabled=!n;
      }
    }).catch(()=>{
      jobs.forEach(job=>job.updates.textContent="照合不可");
      note.textContent="検索の索引を読み込めませんでした。";
    });
  }
  window.UchuWatch={saved,controls};
  all("[data-saved-searches]").forEach(btn=>btn.addEventListener("click",()=>{
    one(".pin-sheet[open]")?.close();
    showSearch("");
  }));
  window.addEventListener("storage",e=>{if(!e.key || e.key===key) sync();});
  window.addEventListener("pageshow",sync);
  sync();
})();
