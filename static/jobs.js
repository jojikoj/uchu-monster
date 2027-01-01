/* 比較に使うのは公開職種のIDだけ。画面で入力した絞り込み条件はリンクに含めない。 */
(() => {
  "use strict";
  const {one,all,el}=Uchu;
  const root=one("[data-research=jobs]");
  if(!root) return;
  const choices=all("[data-choice-role]",root);
  const box=one("#compare",root), output=one("[data-difference]",box);
  const data=new Map(all(".job-card",root).map(c=>[c.id,c]));
  const reply=one("[data-job-reply]",box), field=one("[data-job-url]",box);
  const buttons=all("[data-put]",root);
  const stamp=()=>{
    const now=Date.now();
    all("[data-job-end]",root).forEach(t=>{t.nextElementSibling.hidden=Date.parse(t.dataset.jobEnd)>now;});
  };
  const jump=()=>{box.open=true;};
  function put(id,i) {
    const j=1-i;
    if(!data.has(id)) return;
    if(choices[j].value===id) choices[j].value=choices[i].value;
    choices[i].value=id;
    compare();
  }
  function compare(){
    field.hidden=true;
    reply.textContent="";
    const pair=choices.map(s=>data.get(s.value));
    choices.forEach((s,i)=>{
      for (const option of s.options) option.disabled=option.value===choices[1-i].value;
    });
    for(const b of buttons) {
      const group=b.dataset.put;
      const selected=pair[group==="A"?0:1]===b.closest(".job-card");
      b.setAttribute("aria-pressed",String(selected));
      b.textContent="比較 "+group+(selected?" に選択中":" に入れる");
    }
    const frag=document.createDocumentFragment();
    const columns=["会社・機関","職種の例","勤務地の例","仕事","応募条件の抜粋","歓迎する経験の例","学歴に関する記載","確認時の状況","締切の記載","公式の募集要項"];
    for(const column of columns){
      const row=el("section","","job-diff");
      row.append(el("h3",column));
      pair.forEach((card,i)=>{
        const node=one('[data-col="'+column+'"]',card);
        const cell=el("div","");
        const mark=el("b",i===0?"A":"B","job-mark");
        const value=el("div");
        if(column==="職種の例") {
          const a=el("a",node.textContent+" ↓");
          a.href="#"+card.id;value.append(a);
        } else if(node.tagName==="A"){
          const a=el("a",one('[data-col="会社・機関"]',card).textContent+"の募集要項 ↗");
          a.href=node.href;value.append(a);
        } else {
          for (const child of node.childNodes) value.append(child.cloneNode(true));
        }
        cell.append(mark,value);row.append(cell);
      });
      frag.append(row);
    }
    output.replaceChildren(frag);
    stamp();
  }
  function loadPair(){
    const params=new URLSearchParams(location.search);
    const a=params.get("a"), b=params.get("b");
    if(a!==b && data.has(a) && data.has(b)){
      choices[0].value=a;choices[1].value=b;
      jump();
    }
    if(location.hash==="#compare") jump();
    compare();
  }
  choices.forEach(s=>s.addEventListener("change",compare));
  for(const b of buttons){
    b.addEventListener("click",()=>{
      const card=b.closest(".job-card");
      put(card.id,b.dataset.put==="A"?0:1);
      const feedback=one("[data-pair-status]",root);
      feedback.textContent="比較"+b.dataset.put+"に"+one("h3",card).textContent.trim()+"を選びました。";
    });
  }
  all('a[href="#compare"]',root.parentElement).forEach(a=>a.addEventListener("click",jump));
  window.addEventListener("hashchange",()=>{if(location.hash==="#compare")jump();});
  one("[data-job-copy]",box).addEventListener("click",async()=>{
    const u=new URL(location.origin+location.pathname);
    u.searchParams.set("a",choices[0].value);
    u.searchParams.set("b",choices[1].value);
    u.hash="compare";
    try{
      await navigator.clipboard.writeText(u.href);
      reply.textContent="この2件を比較できるリンクをコピーしました。";
    }catch{
      field.value=u.href;field.hidden=false;field.focus();field.select();
      reply.textContent="選択中のリンクをコピーしてください。";
    }
  });
  window.addEventListener("pageshow",compare);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)stamp();});
  setInterval(stamp,60000);
  loadPair();
})();
