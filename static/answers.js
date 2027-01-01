/* 試算や日程の入力内容は端末内だけで扱う。 */
(() => {
  "use strict";
  const {one, all} = Uchu;
  const times=all("time[data-close-time]");
  function deadlines() {
    const now=Date.now();
    times.forEach(t=>{
      const expired=now>=Date.parse(t.dataset.closeTime);
      t.nextElementSibling.hidden=!expired;
      const save=one(".qa-ics",t.parentElement);
      if(save) save.hidden=expired;
    });
  }
  if (times.length) {
    deadlines();
    window.addEventListener("pageshow",deadlines);
    document.addEventListener("visibilitychange",()=>{if (!document.hidden) deadlines();});
    setInterval(deadlines,60000);
  }
  const panel=one("#by-maker");
  if (panel) {
    const groups=all("[data-cert]",panel), kind=one("[data-cert-kind]",panel);
    const maker=one("[data-cert-maker]",panel), result=one("[data-cert-state]",panel);
    function filter() {
      const names=new Set();
      let total=0,n=0;
      for (const group of groups) {
        let count=0;
        const firms=new Set();
        for (const row of all("[data-maker]",group)) {
          const name=row.dataset.maker;
          row.hidden=!!((kind.value && kind.value!==group.dataset.cert) || (maker.value && maker.value!==name));
          if (!row.hidden) {
            firms.add(name); names.add(name);
            count+=Number(row.dataset.rows);
          }
        }
        group.hidden=!count;
        group.open=!!(count && (kind.value || maker.value));
        if (count) {
          one("[data-cert-amount]",group).textContent=firms.size+"社・"+count+"行";
          one("meter",group).value=count;
          n++; total+=count;
        }
      }
      result.textContent=total ? n+"品種　"+names.size+"社　"+total+"行" :
        "この組み合わせは掲載がありません。品種かメーカーのどちらかを「全て」に戻してください。";
    }
    function reset() { kind.value=""; maker.value=""; filter(); }
    function reveal() {
      const group=groups.find(x=>"#"+x.id===location.hash);
      if (!group) return;
      reset(); group.open=true;
      requestAnimationFrame(()=>group.scrollIntoView({block:"start"}));
    }
    for (const el of [maker,kind]) el.addEventListener("change",filter);
    one("[data-cert-reset]",panel).addEventListener("click",reset);
    window.addEventListener("hashchange",reveal);
    window.addEventListener("pageshow",event=>{if (!event.persisted) reveal();});
    filter(); reveal();
  }
  for (const schedule of all("[data-launch-plan]")) {
    const {year,month}=schedule.elements;
    const marks=all("[data-earlier]",schedule);
    function plan() {
      const target=12*Number(year.value)+Number(month.value)-1;
      const now=new Date(Date.now()+9*60*60*1000);
      const current=now.getUTCFullYear()*12+now.getUTCMonth();
      for (const t of marks) {
        const when=target-Number(t.dataset.earlier), y=Math.floor(when/12), m=when%12+1;
        t.dateTime=y+"-"+String(m).padStart(2,"0");
        t.textContent=y+"年"+m+"月"+(when<current?"（経過）":when===current?"（今月）":"");
      }
    }
    schedule.addEventListener("change",plan);
    schedule.addEventListener("submit",event=>event.preventDefault());
    window.addEventListener("pageshow",plan);
    document.addEventListener("visibilitychange",()=>{if (!document.hidden) plan();});
    plan();
  }
  const yen=n=>n.toLocaleString("ja-JP")+"円";
  for (const quote of all("[data-satcom]")) {
    const {volume,months,device}=quote.elements;
    const support=Number(quote.dataset.satcom);
    function price() {
      const fee=Number(volume.value), t=Number(months.value), hardware=Number(device.value);
      const perMonth=fee+support;
      one("output b",quote).textContent=yen(t*perMonth+hardware);
      one("[data-steps]",quote).textContent="月額 "+yen(fee)+" ＋ サポート "+yen(support)+
        "\n"+yen(perMonth)+" × "+t+"か月"+(hardware?" ＋ 端末 "+yen(hardware):"");
    }
    quote.addEventListener("change",price);
    quote.addEventListener("submit",e=>e.preventDefault());
    window.addEventListener("pageshow",price);
    price();
  }
  const form=one("[data-price-model]");
  if (!form) return;
  const rate=JSON.parse(form.dataset.priceModel);
  const {heat,shake,staff,prep}=form.elements;
  function redraw() {
    const t=Number(heat.value), v=Number(shake.value), self=staff.value==="self";
    const td=self ? rate.self_thermal : rate.thermal;
    const vd=self ? rate.self_vibration : rate.vibration;
    prep.disabled=!v;
    const thermal=t ? td*t+rate.start : 0;
    const extra=prep.checked && v ? rate.option : 0;
    const total=thermal+vd*v+extra;
    one("output b",form).textContent=yen(total);
    one("[data-steps]",form).textContent=[
      t ? "熱真空 "+yen(td)+" × "+t+"日 ＋ 準備 "+yen(rate.start)+" ＝ "+yen(thermal) : "",
      v ? "振動 "+yen(vd)+" × "+v+"日"+(extra?" ＋ 準備 "+yen(extra):"")+" ＝ "+yen(vd*v+extra) : ""
    ].filter(Boolean).join("\n") || "試算する設備の予約日数を選んでください。";
  }
  form.addEventListener("change",redraw);
  form.addEventListener("submit",event=>event.preventDefault());
  window.addEventListener("pageshow",redraw);
  redraw();
})();
