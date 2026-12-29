/* 選定表。数値はこのページにある条件とのみ照合する。送信・永続保存しない。 */
(() => {
  "use strict";
  const {one, all, track} = Uchu;
  const bench = one("[data-bench]");
  if (!bench) return;
  const boxes = all(".measure input", bench);
  const criteria = boxes.map(b => ({
    label: b.closest("label").firstElementChild.textContent,
    unit: b.nextElementSibling.textContent, min: Number(b.dataset.min), max: Number(b.dataset.max)
  }));
  const cards = all(".bench-case", bench);
  const matrix = bench.classList.contains("with-map") ? Uchu.specMap(bench) : null;
  const err = one(".bench-error", bench);
  const nf = new Intl.NumberFormat("ja-JP", {maximumFractionDigits: 6});
  const f = (n) => n !== 0 && Math.abs(n) < 0.000001 ? n.toExponential(3) : nf.format(n);
  const clean = s => s.normalize("NFKC").trim().replace(/[−ー]/g, "-");
  const val = s => /^-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,6})?$|^-?\.\d{1,6}$/.test(s)
    ? Number(s.replace(/,/g, "")) : NaN;
  function show(card, status, summary, text) {
    card.dataset.result = status;
    one("b",card).textContent = summary;
    one("p",card).textContent = text;
  }
  function compare(card, values) {
    const rules = JSON.parse(card.dataset.bounds);
    const fail = [], pass = [];
    let part = false;
    rules.forEach(([lo,hi,full], i) => {
      const n = values[i], c = criteria[i];
      const limits = hi === null ? f(lo) + c.unit + "以上" :
        lo === null ? f(hi) + c.unit + "以下" : f(lo) + "〜" + f(hi) + c.unit;
      const name = c.label + " " + limits;
      const code = bench.dataset.code;
      const budget = (code === "optics" && i === 1) || code === "body" || (code === "motion" && !full);
      const required = (c.unit === "g" ? (code === "body" ? "参考質量" : "質量") : c.unit === "W" ? "公表電力" : "長さ");
      if (lo !== null && n < lo) {
        if (budget) fail.push(required + f(lo) + c.unit + "。上限を" + f(lo-n) + c.unit + "超過");
        else if (code === "electronic" && i === 1) fail.push("対応下限" + f(lo) + "℃を" + f(lo-n) + "℃下回る");
        else fail.push(c.label + "の下限" + f(lo) + c.unit + "まで" + f(lo-n) + c.unit + "不足");
      }
      else if (hi !== null && n > hi) fail.push((code === "electronic" && i === 2 ? "対応上限" : c.label + "の上限") + f(hi) + c.unit + "を" + f(n-hi) + c.unit + "超過");
      else if (full && n < full) {
        part = true;
        pass.push(f(lo) + c.unit + "の動作点を含む。最大推力の条件には" + f(full-n) + c.unit + "不足");
      } else if (full) pass.push(f(lo) + "〜" + f(full) + c.unit + "の記載範囲をカバー");
      else if (budget) {
        const diff = n - lo;
        pass.push(required + f(lo) + c.unit + (diff ? "（上限まで" + f(diff) + c.unit + "）" : "（上限と同じ）"));
      } else if (code === "electronic" && i > 0) {
        pass.push((i === 1 ? "対応下限" + f(lo) : "対応上限" + f(hi)) + "℃");
      } else if (lo === null || hi === null) {
        const diff = Math.abs(n - (lo ?? hi));
        pass.push(name + (diff === 0 ? "（境界値）" : "（差 " + f(diff) + c.unit + "）"));
      } else pass.push(name);
    });
    show(card, fail.length ? "out" : part ? "some" : "in",
      fail.length ? "条件外" : part ? "一部の動作点" : "条件内", [...fail, ...pass].join(" ／ "));
  }
  function calc() {
    let error = "";
    const a = boxes.map((box, i) => {
      const c = criteria[i], n = val(clean(box.value));
      const bad = !Number.isFinite(n) || n < c.min || n > c.max;
      box.setAttribute("aria-invalid", String(bad));
      if (bad && !error) error = c.label + "を" + f(c.min) + "〜" + f(c.max) + c.unit + "の数値で入力してください（小数点以下6桁まで）。";
      return n;
    });
    const [x,y] = a;
    if (!error && bench.dataset.code === "electronic" && a[1] > a[2]) {
      error = "最低温度が最高温度を超えています。両方の値を確認してください。";
      for (const box of boxes.slice(1)) box.setAttribute("aria-invalid","true");
    }
    if (!error && bench.dataset.bench === "mass" && y > x) {
      error = "取り除く体積が加工前の体積を超えています。";
      boxes[1].setAttribute("aria-invalid","true");
    }
    one(".bench-example").hidden = boxes.some((box,i) => a[i] !== Number(box.dataset.start));
    err.hidden = !error;
    err.textContent = error;
    one("[data-field-print]").disabled = !!error;
    one("[data-field-ask]").disabled = !!error;
    one(".bench-results",bench).hidden = !!error;
    one("[data-field-paper]").textContent = error || criteria.map((c,i) => c.label+" "+f(a[i])+c.unit).join("　／　");
    if (error) return;
    if (matrix) matrix.update(a);
    else if (bench.dataset.bench === "ranges") cards.forEach(card => compare(card,a));
    else if (bench.dataset.bench === "mass") {
      show(cards[0],"amount",f((x-y)*2.57)+" g",f(x-y)+" cm³ × 2.57 g/cm³。除いた分は約"+f(y*2.57)+" g");
    } else if (bench.dataset.bench === "aspect") {
      const ratio = y/x;
      const v = Math.abs(ratio-10) < 1e-10 ? "公表例と同じ" : ratio>10 ? "公表例より大きい" : "公表例より小さい";
      show(cards[0],"amount",f(ratio),f(y)+" mm ÷ "+f(x)+" mm。"+v+"比です（公表例は10）。");
    }
  }
  let noted = false;
  for (const box of boxes) {
    box.addEventListener("input", e => { if (!e.isComposing) calc(); });
    box.addEventListener("compositionend", calc);
    box.addEventListener("change", () => {
      if (!noted && err.hidden) { track("spec_check",{category:bench.dataset.code}); noted = true; }
    });
  }
  one("[data-field-reset]").addEventListener("click", () => {
    for (const box of boxes) box.value=box.dataset.start;
    matrix?.reset();
    calc();
    boxes[0].focus({preventScroll:true});
    boxes[0].select();
  });
  one("[data-field-print]").addEventListener("click", () => {
    calc();
    if (!err.hidden) return;
    document.body.classList.add("print-selection");
    track("spec_print",{category:bench.dataset.code});
    window.print();
  });
  const panel = one(".selection-request"), draft = one("[data-draft]",panel);
  const select = one("[data-template]",panel), copy = one("[data-clip]",panel);
  const note = one("[role=status]",panel), save = one("[data-file]",panel);
  const open = one("[data-field-ask]"), receiver = one("[data-receiver]",panel);
  const drafts = new Map();
  let criteriaText, current;
  function refresh() {
    const item = select.selectedOptions[0].dataset;
    const relevant = all("[data-bounds]",bench).filter(row => one("a",row).hash === "#model-" + select.value.slice(2));
    const outside = relevant.length && relevant.every(row => row.dataset.result === "out");
    const partial = relevant.length && relevant.every(row => row.dataset.result === "some");
    const request = outside ? "公開仕様の範囲を外れる条件があります。代替案や調整できる点についてご相談できますか。" :
      partial ? "配分できる電力が公開仕様の一部の動作点に限られます。この条件での対応範囲をお知らせいただけますか。" :
      "上記条件で使えるか、追加で必要な確認事項を教えていただけますか。";
    current = select.value + "|" + criteriaText;
    draft.value = drafts.get(current) ?? Uchu.inquiry.compose({
      ...item, criteria:["検討条件　" + criteriaText, request]
    });
    draft.scrollTop = 0;
    receiver.href = item.url;
    receiver.textContent = item.label;
    copy.disabled = save.disabled = !draft.value.trim();
    note.textContent = drafts.has(current) ? "同じ入力条件で編集した文面を表示しています。" : "";
  }
  function ask(trigger) {
    calc();
    if (!err.hidden) {
      one('[aria-invalid="true"]',bench)?.focus();
      return;
    }
    if (trigger.dataset.useModel) select.value = trigger.dataset.useModel;
    else if (matrix) select.value = "p-" + matrix.preferred();
    criteriaText = one("[data-field-paper]").textContent;
    if (bench.dataset.bench !== "ranges") {
      criteriaText += "\n参考計算　" + one("span",cards[0]).textContent + " " + one("b",cards[0]).textContent +
        "（" + one("p",cards[0]).textContent + "）";
    }
    refresh();
    panel._returnTo = trigger;
    panel.showModal();
    one(".sheet-body",panel).scrollTop=0;
    track("spec_inquiry_open",{category:bench.dataset.code});
  }
  for (const trigger of [open,...all("[data-use-model]")]) trigger.addEventListener("click", () => ask(trigger));
  draft.addEventListener("input", () => {
    drafts.set(current,draft.value);
    note.textContent = "";
    copy.disabled = save.disabled = !draft.value.trim();
  });
  select.addEventListener("change", refresh);
  one("[data-revert]",panel).addEventListener("click", () => {
    if (drafts.has(current) && !confirm("この宛先と条件の下書きを初期状態に戻しますか？")) return;
    drafts.delete(current);
    refresh();
  });
  Uchu.inquiry.actions({copy,save,draft,note,select});
  window.addEventListener("afterprint", () => document.body.classList.remove("print-selection"));
  window.addEventListener("pageshow", calc);
  calc();
})();
