/* 選定表とグラフは同じ型式・同じ仕様値を使う。入力した数値は通信しない。 */
(() => {
  "use strict";
  const {all, one, el, track} = window.Uchu;
  Uchu.specMap = function (bench) {
    const wheel = bench.dataset.code === "wheel";
    const massCol = wheel ? 2 : 1;
    const include = one("[data-include]",bench), sort = one("[data-sort-spec]",bench);
    const table = one(".matrix tbody",bench), frame = one("[data-plot]",bench);
    const panel = one(".scatter",bench), readout = one("[data-plot-note]",bench);
    const clear = one("[data-spec-clear]",bench), compare = one("[data-spec-compare]",bench);
    const zone = one(".match-zone",bench), help = one("[data-pick-status]",bench);
    const target = compare.href;
    const units = all(".measure b",bench).map(x => x.textContent);
    const headers = all(".matrix thead th",bench).slice(2).map((x,i) => x.firstChild.textContent+"（"+units[i]+"）");
    const nf = new Intl.NumberFormat("ja-JP",{maximumFractionDigits:6});
    const fmt = n => nf.format(n);
    const rows = all("tr",table).map((tr,index) => {
      const d = tr.dataset;
      const limits = JSON.parse(d.bounds), mass = limits[massCol][0], size = limits[0][1];
      const cells = all("[data-reading]",tr);
      return {tr, index, d, limits, mass, size, cells, box:one("[data-checked-model]",tr),
        values:cells.map(cell=>cell.firstChild.textContent), href:one("a",tr).href,
        label:d.make + " " + d.title};
    });
    const byMass = (a,b) => a.mass - b.mass || b.size - a.size || a.index - b.index;
    const bySpec = (a,b) => b.size - a.size || byMass(a,b);
    const byProvider = (a,b) => a.index - b.index;
    const by = {mass:byMass, size:bySpec, provider:byProvider};
    const points = [...rows].sort(byMass);
    let ranked = [], visible = [], picked = [], active;
    panel.open = matchMedia("(min-width: 1100px)").matches;
    const xs = wheel ? [50,100,300,1000,3000,10000,20000] : [30,50,100,200,500,1000,1300];
    const ys = wheel ? [.001,.01,.1,1,10,100] : [5,10,30,100,300,1000,3000];
    const pos = (v,ticks) => v <= ticks[0] ? 0 : v >= ticks[ticks.length-1] ? 100 :
      100*Math.log(v/ticks[0])/Math.log(ticks[ticks.length-1]/ticks[0]);
    for (const x of xs.slice(1,-1)) {
      const tick = el("div","","axis-x");
      tick.style.left = pos(x,xs)+"%";
      tick.append(el("span",fmt(x)));
      frame.append(tick);
    }
    for (const y of ys) {
      const tick = el("div","","axis-y");
      tick.style.bottom = pos(y,ys)+"%";
      tick.append(el("span",fmt(y)));
      frame.append(tick);
    }
    function describe(x) {
      const stamp = x.values.map((s,i)=>s+units[i]).join(" ・ ");
      return stamp+(x.fit ? "　条件内" : "　"+x.fail.join("、"));
    }
    function move(by) {
      highlight(points[(points.indexOf(active)+by+points.length)%points.length]);
    }
    one("[data-plot-prev]",bench).addEventListener("click",()=>move(-1));
    one("[data-plot-next]",bench).addEventListener("click",()=>move(1));
    function highlight(x) {
      if (!x) return;
      if (active) {
        active.dot.tabIndex = -1;
        active.dot.setAttribute("aria-pressed","false");
        active.tr.classList.remove("plot-focus");
      }
      active = x;
      one("[data-plot-pos]",bench).textContent=(points.indexOf(x)+1)+"/"+points.length;
      x.tr.classList.add("plot-focus");
      x.dot.tabIndex = 0;
      x.dot.setAttribute("aria-pressed","true");
      const link = el("a",x.label+" ↓");
      link.href=x.href;
      readout.replaceChildren(link,el("span",describe(x)));
    }
    points.forEach((x,i) => {
      const dot = x.dot = el("button","","plot-dot");
      dot.style.left = pos(x.mass,xs)+"%";
      dot.style.bottom = pos(x.size,ys)+"%";
      dot.setAttribute("aria-pressed","false");
      dot.type="button"; dot.tabIndex=-1;
      dot.addEventListener("click",()=>highlight(x));
      dot.addEventListener("focus",()=>highlight(x));
      dot.addEventListener("pointerenter",e=>{ if(e.pointerType==="mouse") highlight(x); });
      dot.addEventListener("keydown",e=>{
        if (e.key!=="ArrowRight" && e.key!=="ArrowLeft") return;
        e.preventDefault();
        const j=(i+(e.key==="ArrowRight"?1:-1)+points.length)%points.length;
        points[j].dot.focus({preventScroll:true});
      });
      x.tr.addEventListener("pointerenter",e=>{
        if(panel.open && e.pointerType==="mouse") highlight(x);
      });
      x.tr.addEventListener("focusin",()=>highlight(x));
      x.box.addEventListener("change",()=>{
        if (x.box.checked && !picked.includes(x) && picked.length<4) picked.push(x);
        else picked=picked.filter(item=>item!==x);
        refreshSelection();
      });
      frame.append(dot);
    });
    function refreshSelection() {
      for (const x of rows) {
        x.box.checked=picked.includes(x);
        x.box.disabled=!x.box.checked && picked.length>=4;
        x.tr.classList.toggle("spec-picked",x.box.checked);
      }
      clear.hidden=!picked.length;
      compare.setAttribute("aria-disabled",String(picked.length<2));
      compare.textContent=picked.length<2 ? "比較する（"+picked.length+"/4）" : picked.length+"件を比較する →";
      if (picked.length>=2) compare.href=target+"#compare="+picked.map(x=>"p-"+x.d.spec).join("+");
      else compare.removeAttribute("href");
      help.textContent=picked.length ?
        picked.map(x=>x.d.title).join("、") + (picked.length<2?"　あと1件選んでください。":"　仕様の比較表を開けます。") :
        "型式名で詳細へ。4件まで選んで比較できます。CSVには表示中の行を収録します。";
      one("[data-spec-csv]",bench).textContent=picked.length?"選択分のCSV":"表示分のCSV";
    }
    function apply(values) {
      zone.style.width=pos(values[massCol],xs)+"%";
      zone.style.height=(100-pos(values[0],ys))+"%";
      for (const x of rows) {
        x.fail=[];
        x.limits.forEach(([lo,hi],i)=>{
          const v=values[i], below=lo!==null && v<lo, above=hi!==null && v>hi;
          const cell=x.cells[i];
          let detail="";
          if (below || above) {
            const delta=fmt(below?lo-v:v-hi)+units[i];
            if (i===0) detail=delta+"不足";
            else if (wheel && i===1) detail=delta+(below?"低い":"高い");
            else detail=delta+"超過";
            x.fail.push(detail);
          }
          one("small",cell).textContent=detail;
          cell.classList.toggle("over",!!detail);
        });
        x.fit=x.fail.length===0;
        x.d.result=x.fit?"in":"out";
        x.dot.classList.toggle("is-fit",x.fit);
        x.dot.setAttribute("aria-label",x.label+"　"+describe(x));
        one("em",x.tr).textContent=x.fit?"条件内":"条件外";
      }
      display();
    }
    function display() {
      ranked = [...rows].sort((a,b)=>Number(b.fit)-Number(a.fit)||by[sort.value](a,b));
      const count=ranked.filter(x=>x.fit).length;
      const allVisible=include.checked || !count;
      const heading=one("[data-within]",bench);
      heading.replaceChildren(el("strong",count+"件"),document.createTextNode("が条件内 ／ 全"+rows.length+"件"));
      one("[data-none-fit]",bench).hidden=!!count;
      include.disabled=!count || count===rows.length;
      include.parentElement.hidden=include.disabled;
      visible=ranked.filter(x=>allVisible||x.fit);
      for (const x of ranked) {
        x.tr.hidden=!visible.includes(x);
        table.append(x.tr);
      }
      picked=picked.filter(x=>visible.includes(x));
      refreshSelection();
      highlight(visible[0]);
      one(".matrix-wrap",bench).scrollTop=0;
    }
    function exportCSV() {
      const marked=picked.length ? picked : visible;
      const title=one("[data-field-paper]").textContent;
      const lines=[["企業・ブランド","型式","照合結果",...headers,"条件外の差","入力値","詳細","出典","確認日"]];
      const when=one(".field-meta time").dateTime;
      for (const x of marked) lines.push([x.d.make,x.d.title,x.fit?"条件内":"条件外",
        ...x.values.map(n=>n.replace(/,/g,"")),x.fail.join("、"),title,x.href,x.d.doc,when]);
      const quote=n=>'"'+String(n).replace(/^\s*[=+@-]/,s=>"'"+s).replace(/"/g,'""')+'"';
      const csv=lines.map(r=>r.map(quote).join(",")).join("\r\n");
      const a=el("a","");
      a.href=URL.createObjectURL(new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8"}));
      a.download="uchu-"+bench.dataset.code+".csv";
      document.body.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      track("spec_export",{category:bench.dataset.code,items_count:marked.length});
    }
    one("[data-spec-csv]",bench).addEventListener("click",exportCSV);
    include.addEventListener("change",display);
    sort.addEventListener("change",display);
    clear.addEventListener("click",()=>{
      picked=[];refreshSelection();visible[0].box.focus({preventScroll:true});
    });
    return {
      update:apply,
      preferred:()=>(picked[0]||visible[0]).d.spec,
      reset(){sort.value="mass";include.checked=false;picked=[];}
    };
  };
})();
