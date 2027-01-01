/* 公開資料の比較。入力はこのページ内でのみ使用し、共有・保存には資料のIDと出典だけを使う。 */
(() => {
  "use strict";
  const {one, all, el, searchKey, terms, match, showSearch, track} = Uchu;
  const root = one("[data-research]");
  if (!root) return;
  const size = Number(root.dataset.pageSize) || 20;
  const q = one("[data-local-query]", root), filters = all("[data-facet]", root);
  const buttons = all("[data-filter]", root), counter = one("[data-local-count]", root);
  const more = one("[data-local-more]", root), showAll = one("[data-local-all]", root);
  const csv = one("[data-local-csv]", root), active = new Map();
  const order = one("[data-order]", root), historyList = one(".history-list", root);
  const routeList=one("[data-route-list]",root);
  const prices = historyList ? all("[data-band-bar]",root) : [];
  const numbers = all("[data-band-number]",root);
  const selection=one("[data-active-summary]",root);
  const vendors=new Map(), selectedVendor=one(".vendor-picked",root);
  const cards = all("[data-research-item]",root).map((card,index) => {
    const d = {...card.dataset};
    if (root.dataset.research==="fleet") d.satellite=Uchu.norm(one("[data-col=衛星]",card).textContent);
    if (routeList) {
      // 単価契約だけの欄を0円として扱わない。
      d.price=d.price==="" ? null : Number(d.price);
      d.size=d.price===null ? "unit" : d.price<10000000 ? "small" : "large";
    }
    if (historyList) {
      d.price = Number(d.price);
      d.size = d.price < 10000000 ? "small" : "large";
      const md=one("time",card).dateTime.slice(5);
      d.timing = md==="04-01" ? "april|first" : md.startsWith("04") ? "april" : d.span.includes("common") ? "late" : "after";
      if (d.party) {
        if (!vendors.has(d.party)) vendors.set(d.party, {names:new Set(), count:0});
        const record=vendors.get(d.party);
        record.names.add(one(".party",card).textContent);
        record.count++;
      }
      d.no=card.id.split("-")[2];
      d.words=[d.words||"",d.area==="unassigned"?"":d.area,"No."+d.no,"原表"+d.no,d.year+"-"+d.no].join(" ");
    }
    // 分類ラベルや操作リンクを含めると「清掃」に輸送契約まで混ざり、金額の集計が変わる。
    const text = historyList
      ? [one("h3 a",card).textContent, one(".party",card).textContent, one("time",card).dateTime].join(" ")
      : ["fund","forecast","earth","startups","financing","jobs","flights","terms","routes","deals","fleet","cabinet"].includes(root.dataset.research) ? one("h3",card).textContent : card.textContent;
    return {card, index, d, key:searchKey(text+" "+(d.words||""))};
  });
  function summary() {
    const byPrice=hits.map(x=>x.d.price).filter(Number.isFinite).sort((a,b)=>a-b), n=byPrice.length;
    const units=one("[data-summary=unit]",root);
    if (units) units.textContent=(hits.length-n).toLocaleString("ja-JP")+"行";
    const mid=n?(byPrice[Math.floor((n-1)/2)] + byPrice[Math.floor(n/2)]) / 2 : null;
    one("[data-summary=count]").textContent=n.toLocaleString("ja-JP")+"行";
    one("[data-summary=median]").textContent=n?mid.toLocaleString("ja-JP")+"円":"該当なし";
    one("[data-summary=low]").textContent=byPrice.filter(p=>p<10000000).length.toLocaleString("ja-JP")+"行";
    const freq=prices.map(()=>0);
    if (prices.length) hits.forEach(x=>freq[Number(x.d.band)]++);
    const max=Math.max(1,...freq);
    freq.forEach((v,i)=>{
      numbers[i].textContent=v.toLocaleString("ja-JP")+"行";
      prices[i].style.width=(100*v/max)+"%";
    });
    if (order.value==="older") hits.reverse();
    if (["large","small"].includes(order.value)) {
      const dir=order.value==="large"?-1:1;
      hits.sort((a,b)=>Number(a.d.price===null)-Number(b.d.price===null) ||
        dir*(a.d.price-b.d.price) || a.index-b.index);
    }
  }
  function dealRow(card) {
    const row=new Map([["契約日",one("time",card).dateTime],["契約年度",card.dataset.year],["仕事の要約",one("h3 a",card).textContent],
      ["仕事の分類",card.dataset.kind],["契約先",one(".party",card).textContent],["金額（円）",card.dataset.price],
      ["件名の対象期間",one("[data-scope]",card)?.textContent || ""],
      ["複数年度の対象と判定",card.dataset.period==="multi"?"該当":"—"],
      ["方式",card.dataset.method],["原表番号",card.id.split("-")[2]],["出典",one(".original",card).href]]);
    row.set("契約先の都道府県（作業場所とは別）",card.dataset.area==="unassigned" ? "" : card.dataset.area);
    const plan=one(".deal-links a[href*='/forecast/']",card);
    if (plan) row.set("関連する公告予定",plan.href);
    return row;
  }

  let hits = [], limit = size;
  function set(name, value) {
    if (value) active.set(name, value);
    else active.delete(name);
    filters.filter(e=>e.dataset.facet===name).forEach(e=>e.value=value || "");
  }
  function clear() {
    active.clear();
    q.value = "";
    if (order) order.value="date";
    for (const f of filters) set(f.dataset.facet, f.dataset.initial || "");
  }
  function unpin() {
    if (location.hash || history.state?.research) history.replaceState(null,"",location.pathname + location.search);
  }
  function refresh(nextLimit=size, reveal=null) {
    const ref=historyList && q.value.match(/^(\d{4}-\d\d-\d\d) No\.(\d+)$/);
    const number=(historyList || routeList) && q.value.normalize("NFKC").trim().match(/^(?:原表|no\.?|番号|#)\s*(\d+)$/i);
    const words = ref || number ? [] : terms(root.dataset.research==="terms" ? q.value.replace(/(?:とは何の略|は何の略|とは|の意味|って何|の略)[？?。]?\s*$/,"") : q.value);
    // StriX-1の検索で、11機目や14機目が混ざらないようにする。
    const satellite=root.dataset.research==="fleet" && Uchu.norm(q.value);
    const unit=satellite && cards.find(({d})=>d.satellite===satellite);
    const selected=Array.from(active);
    hits = cards.filter(({d,key,card}) =>
      (!unit || unit.card===card) && (!ref || (d.no===ref[2] && one("time",card).dateTime===ref[1])) &&
      (!number || d.no===number[1]) && selected.every(([k,v]) => d[k]===v || (d[k]||"").split("|").includes(v)) && (unit || match(key,words)));
    if (selection) {
      const parts=selected.map(([key,value])=>{
        const facet=filters.find(f=>f.dataset.facet===key);
        const btn=buttons.find(b=>b.dataset.filter===key && b.dataset.value===value);
        return facet?.selectedOptions[0]?.textContent || btn?.textContent || "";
      }).filter(Boolean);
      if (q.value.trim()) parts.push("「"+q.value.trim()+"」");
      one("[data-active-description]",selection).textContent=parts.join(" ／ ");
      selection.hidden=parts.length===0;
    }
    if (historyList || routeList) summary();
    limit = Math.max(nextLimit, reveal ? hits.findIndex(x=>x.card===reveal)+1 : 0);
    const visible = new Set(hits.slice(0, limit));
    cards.forEach(x=>{
      const hide = !visible.has(x);
      if (x.card.hidden!==hide) x.card.hidden=hide;
    });
    if (routeList) {
      const frag=document.createDocumentFragment();
      visible.forEach(({card})=>frag.append(card));
      routeList.prepend(frag);
    }
    if (historyList) {
      const frag=document.createDocumentFragment();
      const vendor=vendors.get(active.get("party"));
      selectedVendor.hidden=!vendor;
      if (vendor) {
        one("[data-vendor-name]",root).textContent=Array.from(vendor.names).join(" ／ ")+ " の契約";
        one("[data-vendor-table]",root).hash="party-"+active.get("party");
      }
      visible.forEach(({card,d})=>{
        frag.append(card);
        const n=vendors.get(d.party)?.count;
        if (n>1) {
          let btn=one("[data-same-party]",card);
          if (!btn && !vendor) {
            let links=one(".deal-links",card);
            if (!links) { links=el("div","","deal-links");card.append(links); }
            btn=el("button","この契約先の"+n+"行を見る","reset-link");
            btn.type="button";
            btn.dataset.sameParty=d.party;
            btn.setAttribute("aria-label",btn.textContent+"（"+one(".party",card).textContent.trim()+"）");
            links.prepend(btn);
          }
          if (btn) btn.hidden=!!vendor;
        }
      });
      historyList.prepend(frag);
      historyList.classList.add("ready");
    }
    buttons.forEach(b=>b.setAttribute("aria-pressed",String(active.get(b.dataset.filter)===b.dataset.value)));
    one("[data-local-empty]",root).hidden = !!hits.length;
    counter.textContent = (hits.length===cards.length ? "全" : "") + hits.length.toLocaleString("ja-JP") + counter.dataset.unit +
      (hits.length>limit ? "（" + visible.size + counter.dataset.unit + "表示）" : "");
    if (csv) csv.disabled = !hits.length;
    more.hidden = showAll.hidden = limit>=hits.length;
    if (!more.hidden) more.textContent = "次の" + Math.min(size,hits.length-limit) + (counter.dataset.unit==="機"?"機":"件")+"を表示";
    root.dispatchEvent(new CustomEvent("research:change",{detail:{count:hits.length}}));
  }
  // 絞り込みはこのタブの履歴のみに保持。検索語をURLや計測イベントに渡さない。
  function remember(y=scrollY) {
    const research={path:location.pathname, hash:location.hash, active:Array.from(active),
      query:q.value, order:order?.value, limit, y};
    // 一部ブラウザには短時間の履歴更新回数に制限がある。絞り込み自体は継続する。
    try { history.replaceState({...history.state,research},""); }
    catch (err) { if (err.name!=="SecurityError") throw err; }
  }
  function resume() {
    const state=history.state?.research;
    if (!state || state.path!==location.pathname || state.hash!==location.hash) return false;
    active.clear();
    filters.forEach(f=>f.value="");
    for (const [key,value] of state.active) set(key,value);
    q.value=state.query;
    if (order) order.value=state.order;
    refresh(state.limit);
    requestAnimationFrame(()=>scrollTo({top:state.y,behavior:"instant"}));
    return true;
  }
  function go() {
    const id = location.hash.slice(1);
    const dst = document.getElementById(id);
    if (!id) {clear(); refresh(); return;}
    if (!dst || !root.contains(dst)) return;
    if (dst.hasAttribute("data-track")) {
      dst.open=true;
      refresh();
      const title=one("summary",dst);
      title.focus({preventScroll:true});
      dst.scrollIntoView({block:"start",behavior:"instant"});
      return;
    }
    if (dst.dataset.jump) {
      clear();
      set(dst.dataset.jump,dst.dataset.choice);
      if (dst.dataset.jump==="party") {
        const params=new URLSearchParams(location.search);
        const scope=params.get("scope");
        if (["common","fiscal"].includes(scope)) set("span",scope);
        const item=all("[data-job]",root).find(o=>o.dataset.job===params.get("job"));
        if (item) set("kind",item.value);
      }
      for (const name of ["year","month","span","period","maker","owner","included"]) {
        const choice=dst.dataset["jump"+name[0].toUpperCase()+name.slice(1)];
        if (choice) set(name,choice);
      }
      refresh();
      // 直接開くと、読み込み完了時にブラウザがカードのアンカーへ再移動する。
      const jump=()=>{
        if (location.hash!=="#"+id) return;
        const target=selection&&!selection.hidden ? selection :
          selectedVendor&&!selectedVendor.hidden ? selectedVendor : one("#find",root);
        target.focus({preventScroll:true});
        target.scrollIntoView({block:"start",behavior:"instant"});
        remember();
      };
      jump();
      if (document.readyState!=="complete") window.addEventListener("load",()=>{
        requestAnimationFrame(jump);
      },{once:true});
    } else if (dst.hasAttribute("data-research-item")) {
      clear();
      if (dst.dataset.expiry) set("expiry",dst.dataset.expiry);
      if (historyList) {
        q.value=one("time",dst).dateTime+" No."+id.split("-")[2];
      }
      refresh(size,dst);
      dst.focus({preventScroll:true});
      dst.scrollIntoView({block:"start",behavior:"instant"});
    }
  }
  if (historyList) {
    historyList.addEventListener("click",e=>{
      const btn=e.target.closest("[data-same-party]");
      if (!btn) return;
      unpin(); clear(); set("party",btn.dataset.sameParty);
      refresh();
      one("[data-release-vendor]",root).focus({preventScroll:true});
      one("#find",root).scrollIntoView({block:"start"});
    });
    one("[data-release-vendor]",root).addEventListener("click",()=>{
      set("party",""); unpin(); refresh(); q.focus();
    });
  }
  function extend(n) {
    const first = hits[limit]?.card;
    refresh(n);
    if (first) {first.focus({preventScroll:true}); first.scrollIntoView({block:"start"});}
  }
  if (order) order.addEventListener("change",()=>{unpin();refresh();});
  q.addEventListener("input",()=>{unpin();refresh();});
  filters.forEach(f=>f.addEventListener("change",()=>{
    if (f.dataset.facet==="vendor") set("party","");
    set(f.dataset.facet,f.value); unpin(); refresh();
  }));
  buttons.forEach(b=>b.addEventListener("click",()=>{
    const {filter,value}=b.dataset;
    set(filter,active.get(filter)===value?"":value); unpin(); refresh();
  }));
  all("[data-local-reset]",root).forEach(b=>b.addEventListener("click",()=>{
    unpin(); clear(); refresh(); q.focus();
  }));
  one("[data-local-site]",root).addEventListener("click",()=>showSearch(q.value));
  more.addEventListener("click",()=>extend(limit+size));
  showAll.addEventListener("click",()=>extend(cards.length));
  if (csv) csv.addEventListener("click",()=>{
    const rows=hits.map(({card})=>{
      const row = historyList ? dealRow(card) : new Map(all("[data-col]",card).map(t=>[t.dataset.col,
        t.hasAttribute("data-href") ? t.href : t.dataset.raw || t.textContent.replace(/\s+/g," ").trim()]));
      row.set("資料確認日",root.dataset.checked);
      row.set("UCHU",location.origin + location.pathname + "#" + card.id);
      return row;
    });
    const headers=root.dataset.csvFields ? JSON.parse(root.dataset.csvFields) : Array.from(new Set(rows.flatMap(r=>Array.from(r.keys()))));
    if (root.dataset.research==="forecast") {
      const rank=s=>s==="UCHU"?100:s==="資料確認日"?99:s==="原表の注記"?90:
        s.startsWith("参考契約")?10+Number(s.match(/\d+/)?.[0]):0;
      headers.sort((a,b)=>rank(a)-rank(b));
    }
    const values=[headers,...rows.map(r=>headers.map(k=>r.get(k)||""))];
    function quote(val) {
      const safe = /^[\s\uFEFF]*[=+\-@＝＋－＠]/.test(val) ? "'" + val : val;
      return '"' + safe.replace(/"/g,'""') + '"';
    }
    const blob = new Blob(["\ufeff", values.map(r=>r.map(quote).join(",")).join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"});
    const a = el("a");
    a.download = "uchu-" + root.dataset.research + "-" + root.dataset.checked + ".csv";
    a.href=URL.createObjectURL(blob);
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    track("research_csv",{content_type:root.dataset.research,items_count:hits.length});
  });
  document.addEventListener("click",e=>{
    const a=e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey ||
        a.download || a.target || a.protocol==="blob:") return;
    remember();
    if (!a.hash || a.origin!==location.origin || a.pathname!==location.pathname || a.search!==location.search) return;
    const dst=document.getElementById(a.hash.slice(1));
    if (!dst) return;
    e.preventDefault();
    if (location.hash!==a.hash) history.pushState(null,"",a.hash);
    // 同じ見出しを選択しても表を作り直さない。外部や全体検索からの移動では対象を表示。
    if (dst.hasAttribute("data-research-item") && !dst.hidden && root.contains(a)) {
      dst.focus({preventScroll:true});
      dst.scrollIntoView({block:"start",behavior:"instant"});
    } else if (dst.matches("[data-jump], [data-research-item], [data-track]")) go();
    else dst.scrollIntoView({block:"start",behavior:"instant"});
    remember();
  });
  window.addEventListener("hashchange",()=>{if (!resume()) go();});
  window.addEventListener("pagehide",()=>remember());
  function updateDates() {
    const now=Date.now();
    let changed=false;
    cards.forEach(({card,d})=>{
      const expiry=Date.parse(d.expires)<=now?"past":"future";
      if (d.expiry!==expiry) {
        changed=true;
        d.expiry=card.dataset.expiry=expiry;
        one(".agenda-expired",card).hidden=expiry!=="past";
      }
    });
    all("[data-save-before]",root).forEach(a=>a.hidden=Date.parse(a.dataset.saveBefore)<=now);
    if (changed) refresh(limit);
  }
  if (root.dataset.research==="agenda") {
    updateDates();
    setInterval(updateDates,30000);
    window.addEventListener("pageshow",updateDates);
  }
  const budgetButtons=all("[data-budget-show]",root);
  if (budgetButtons.length) {
    const select=key=>{
      for (const b of budgetButtons) b.setAttribute("aria-pressed",String(b.dataset.budgetShow===key));
      all("[data-budget-view]",root).forEach(table=>table.hidden=table.dataset.budgetView!==key);
    };
    budgetButtons.forEach(b=>b.addEventListener("click",()=>select(b.dataset.budgetShow)));
    select("base");
  }
  const fields = all("[data-crew]");
  if (fields.length) {
    const result = one("[data-crew-result]");
    const estimate = () => {
      const [total, done, teams, daily] = fields.map(e=>e.valueAsNumber);
      const missing = fields.find(e=>!Number.isInteger(e.valueAsNumber) || !e.validity.valid);
      fields.forEach(e=>e.setAttribute("aria-invalid", String(e === missing || (!missing && e.dataset.crew==="done" && done > total))));
      if (missing) {
        result.textContent = "各欄に整数を入力してください。調査済みは0以上、ほかは1以上で、上限は各100万です。";
      } else if (done > total) {
        result.textContent = "調査済みの数が候補数を超えています。";
      } else {
        const left = total - done, capacity = teams * daily;
        result.textContent = "残り" + left.toLocaleString("ja-JP")+"か所。1日"+capacity.toLocaleString("ja-JP")+
          "か所で、あと"+Math.ceil(left / capacity).toLocaleString("ja-JP")+"日";
      }
    };
    fields.forEach(e=>e.addEventListener("input",estimate));
    one("[data-crew-reset]").addEventListener("click",()=>{
      fields.forEach(e=>e.value=e.defaultValue);
      estimate();
    });
    estimate();
  }
  clear();
  if (!resume()) {
    const dst=document.getElementById(location.hash.slice(1));
    if (dst && root.contains(dst) && dst.matches("[data-jump], [data-research-item], [data-track]")) go();
    else refresh();
  }
})();
