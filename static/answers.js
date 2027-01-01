/* 日数・操作の分担は端末内の計算のみに使う。 */
(() => {
  "use strict";
  const {one, all} = Uchu;
  const times=all("time[data-close-time]");
  function deadlines() {
    const now=Date.now();
    times.forEach(t=>{t.nextElementSibling.hidden=now<Date.parse(t.dataset.closeTime);});
  }
  if (times.length) {
    deadlines();
    window.addEventListener("pageshow",deadlines);
    document.addEventListener("visibilitychange",()=>{if (!document.hidden) deadlines();});
    setInterval(deadlines,60000);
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
