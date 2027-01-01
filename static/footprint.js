/* 画素の大きさと範囲を比較する幾何学上の目安。撮像結果の推定ではない。 */
(() => {
  "use strict";
  const {one,all}=window.Uchu;
  const panel=one("[data-pixel]");
  if (!panel) return;
  const sides=all("[data-side]",panel), step=one("[data-step]",panel), answer=one("[data-pixel-output]",panel);
  const box=one("[data-pixel-target]",panel), grid=one("#pixel-grid",panel), lines=one("[data-pixel-lines]",panel);
  const note=one("[data-pixel-key]",panel), description=note.textContent;
  function measure(v) {
    if (v<.01) return "0.01未満";
    const n=Math.round(v*100)/100;
    return (Math.abs(n-v)>1e-7?"約":"")+n.toLocaleString("ja-JP");
  }
  function draw() {
    const invalid=sides.some(e=>!e.validity.valid);
    sides.forEach(e=>e.setAttribute("aria-invalid",String(!e.validity.valid)));
    one("figure",panel).hidden=invalid;
    if (invalid) {
      answer.textContent="横と縦はそれぞれ1〜100,000mの整数で入力してください。";
      return;
    }
    const [x,y]=sides.map(e=>e.valueAsNumber/Number(step.value));
    answer.textContent="横 "+measure(x)+" × 縦 "+measure(y)+" 画素分";
    const px=Math.min(172/Math.max(1,x),118/Math.max(1,y));
    grid.setAttribute("width",px);
    grid.setAttribute("height",px);
    one("[data-grid-line]",grid).setAttribute("d","M0 "+px+" V0 H"+px);
    box.setAttribute("width",x*px);
    box.setAttribute("height",y*px);
    lines.style.display=px<4?"none":"";
    note.textContent=px<4?"青い範囲が区画。細かい格子線は省略しています。":description;
  }
  sides.forEach(e=>e.addEventListener("input",draw));
  step.addEventListener("change",draw);
  one("[data-pixel-reset]",panel).addEventListener("click",()=>{
    sides.forEach(e=>e.value=e.defaultValue); step.selectedIndex=0; draw();
  });
  draw();
})();
