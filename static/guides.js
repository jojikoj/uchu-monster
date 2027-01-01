/* 実務ガイド。入力語、金額、編集した文面は送信も保存もしない。 */
(() => {
  "use strict";
  const {one, all, searchKey, terms, match, showSearch, el} = Uchu;
  const lib = one("[data-guide-library]");
  if (lib) {
    const query = one("[data-guide-q]"), filters = all("[data-guide-topic]");
    const cards = all("[data-topic]", lib).map(card => ({
      card, topic:card.dataset.topic, text:searchKey(card.textContent + " " + card.dataset.key)
    }));
    let topic = "";
    const render = () => {
      const words = terms(query.value);
      let n = 0;
      for (const c of cards) {
        c.card.hidden = !!(topic && topic !== c.topic) || !match(c.text, words);
        if (!c.card.hidden) ++n;
      }
      for (const t of filters) t.setAttribute("aria-pressed", String(topic === t.dataset.guideTopic));
      one("[data-guide-count]").textContent = n + "本の記事";
      const status = one("[data-guide-status]");
      if (status) status.textContent = n + "本の記事";
      one("[data-guide-none]").hidden = n !== 0;
    };
    const choose = key => {
      topic = key;
      if (location.hash || topic) history.replaceState(null, "", location.pathname + location.search + (key ? "#" + key : ""));
      render();
    };
    const readHash = () => {
      topic = filters.map(i => i.dataset.guideTopic).find(i => i === location.hash.slice(1)) || "";
      render();
    };
    for (const f of filters) f.addEventListener("click", () => choose(f.dataset.guideTopic));
    window.addEventListener("hashchange", readHash);
    query.addEventListener("input", render);
    one("[data-guide-reset]").addEventListener("click", () => { query.value = ""; choose(""); });
    one("[data-guide-site]").addEventListener("click", () => showSearch(query.value));
    readHash();
  }
  const toc = one(".article-toc");
  if (toc) {
    const links = all("a[href^='#']", toc).map(a => [a, document.getElementById(a.hash.slice(1))]).filter(v => v[1]);
    const inline = matchMedia("(min-width:1001px) and (max-width:1170px), (max-width:880px)");
    const arrange = () => { toc.open = !inline.matches; };
    arrange();
    inline.addEventListener("change", arrange);
    let current = null, computing = false;
    const highlight = () => {
      computing = false;
      let active;
      for (const [link, target] of links) {
        if (target.getBoundingClientRect().top < 145) active = link;
      }
      if (active !== current) {
        if (current) current.removeAttribute("aria-current");
        if (active) active.setAttribute("aria-current", "location");
        current = active;
      }
    };
    highlight();
    document.addEventListener("scroll", () => {
      if (!computing) { computing = true; requestAnimationFrame(highlight); }
    },{passive:true});
  }
  const picker = one("[data-lab-filter]");
  if (picker) {
    const table = picker.nextElementSibling, rows = all("tbody tr",table);
    const select = one("[data-lab-role]"), buttons = all("[data-lab-kind]");
    let mode = "すべて";
    function labs() {
      let count = 0;
      const roles = select.value.split("|");
      for (const row of rows) {
        const tests = row.cells[1].textContent, role = row.cells[2].textContent;
        const valid = mode === "すべて" || (mode === "両方" ? ["熱真空", "振動"].every(k => tests.includes(k)) : tests.includes(mode));
        row.hidden = !valid || !roles.some(k => role.includes(k));
        if (!row.hidden) count++;
      }
      for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.labKind === mode));
      one("[data-lab-count]").textContent = count ? count + "窓口" : "該当なし。条件を減らしてください。";
      table.hidden = count === 0;
    }
    for (const b of buttons) b.addEventListener("click", () => { mode = b.dataset.labKind; labs(); });
    select.addEventListener("change", labs);
    one("[data-lab-reset]").addEventListener("click", () => { mode = "すべて"; select.value = ""; labs(); });
    labs();
  }
  const number = value => value.toLocaleString("ja-JP", {maximumFractionDigits:2});
  const yen = value => number(value) + "円";
  const man = value => number(value) + "万円";
  function calculate(box) {
    const key = box.dataset.calculator, inputs = all("input[type=number]", box);
    const params = {}, details = one("[data-breakdown]", box), result = one("[data-total]", box);
    const lab = one("[data-lab-select]", box)?.value;
    const line = text => details.append(el("div", text));
    if (lab) {
      one("[data-lab-advice]", box).hidden = lab !== "hokudai";
      for (const part of all("[data-lab-add]", box)) part.hidden = !lab.startsWith("hoku");
      const daily = lab.includes("nagoya") || lab.includes("kyutech");
      for (const part of all("[data-lab-units]", box)) part.hidden = (part.dataset.labUnits === "day") !== daily;
      for (const part of all("[data-k-choice]", box)) part.hidden = !lab.includes("kyutech") ||
        (part.dataset.kChoice === "vibration" && lab !== "v-kyutech");
    }
    details.replaceChildren();
    let message = "";
    for (const input of inputs) {
      if (input.closest("[hidden]")) continue;
      if (!input.validity.valid || !Number.isFinite(input.valueAsNumber)) {
        input.setAttribute("aria-invalid", "true");
        if (!message) message = input.closest("label").firstChild.textContent.trim() + "は" + input.min + "〜" + number(Number(input.max)) + "の" +
          (input.step === "1" ? "整数" : "数値（" + input.step + "刻み）") + "を入力してください。";
      } else {
        input.removeAttribute("aria-invalid");
        params[input.dataset.value] = input.valueAsNumber;
      }
    }
    result.parentElement.classList.toggle("is-error", !!message);
    if (message) { result.textContent = message; return; }
    if (key === "lab-cost") {
      const {duration, days, advice} = params;
      let total;
      if (lab.includes("nagoya")) {
        const rate = lab === "nagoya" ? 38800 : 21800;
        total = days * rate;
        line(yen(rate) + " × " + days + "日。利用区分、消費税と1日の利用時間は窓口で確認してください。");
      } else if (lab.includes("kyutech")) {
        const vib = lab === "v-kyutech", small = lab === "kyutech-small";
        const op = one("[data-operator]", box).checked ? 45000 : 0;
        const prep = vib ? (one("[data-prepare]", box).checked ? 20000 : 0) : small ? 30000 : 50000;
        const consult = one("[data-consult]", box).checked ? 30000 : 0;
        const report = vib && one("[data-iso]", box).checked ? 20000 : 0;
        const rate = small ? 15000 : 20000;
        total = (rate + op + 30000) * days + prep + consult + report;
        line("1日分は機器 " + yen(rate) + "、操作 " + yen(op) + "、成果譲渡 30,000円。これを" + days + "日分。");
        line("準備 " + yen(prep) + "、事前相談 " + yen(consult) + (vib ? "、報告書 " + yen(report) : ""));
        line("一般向け。消耗品とクリーンブース使用料は別。税の扱いと成果譲渡の条件は窓口に確認してください。");
      } else if (lab.startsWith("v-tokyo")) {
        const rate = Number(one("[data-lab-select]", box).selectedOptions[0].dataset.rate);
        total = rate * duration;
        line((lab.includes("request") ? "依頼試験 T311111" : "機器利用 S61421") + "　" + yen(rate) + " × " + duration + "時間（税込）");
        line("中小料金の適用と、治具や準備作業の追加費用を確認してください。");
      } else if (lab.startsWith("hoku")) {
        const rate = lab === "hokudai" ? 3900 : 3000;
        const consult = (advice || 0) * 14300;
        const training = one("[data-training]", box).checked ? 17600 : 0;
        total = duration * rate + training + consult;
        line("設備 " + yen(rate) + " × " + duration + "時間 ＝ " + yen(duration * rate));
        line("講習 " + yen(training) + (lab === "hokudai" ? "　技術相談 " + yen(consult) + (advice ? "（14,300円 × " + advice + "時間）" : "") : "　技術相談料は含みません。"));
        line("初回は受講者1人、装置利用は整数時間の例です。講習中の装置利用料は別途加えていません。");
      } else {
        const outside = lab.endsWith("other");
        const rate = (lab.startsWith("v-") ? 3770 : 5600) * (outside ? 2 : 1);
        total = rate * duration;
        line((outside ? "県外料金（県内の2倍）" : "県内料金") + " " + yen(rate) + " × " + duration + "時間");
        line("1時間未満は切り上げた時間を入力してください。準備や温度調整の課金は施設に確認します。");
      }
      result.textContent = "設備利用料などの合計　" + yen(total);
    } else if (key === "gas-cost") {
      const runs = Math.ceil(params.species / 4);
      result.textContent = "通常料金の試算　" + yen(runs * 100000 + params.species * 50000);
      line(number(params.species) + "種類 × 3検体 ＝ " + number(params.species * 3) + "検体。測定は" + number(runs) + "回分です。");
      line("機器使用料 100,000円 × " + number(runs) + "回 ＋ 50,000円 × " + number(params.species) + "種");
      line("通常の試料で情報を開示できる場合。1回の納期は1か月以上。全体の納期と税の扱いは窓口に確認してください。");
    } else if (key === "lab-size") {
      const {width, depth, height, base} = params;
      // 軸を勝手に入れ替えない。0.1mm単位で比較し、小数の加算誤差を避ける。
      const axes = [width, depth, Math.round((height + base) * 10) / 10];
      const labels = ["幅", "奥行き", "高さ"];
      const differ = limits => axes.flatMap((v,i) => v > limits[i] ?
        [labels[i] + "が" + number(v - limits[i]) + "mm超過"] : []);
      const astrex = [250,320,250]; // 公式の記載順は W×H×D。こちらは W×D×H。
      const nec = [[1500,1500,500], [900,900,500], [500,500,250], [600,700,600],
                   [800,1200,600], [600,1100,650]];
      const over = differ(astrex);
      result.textContent = axes.map(number).join(" × ") + " mm（幅・奥行き・高さ）";
      line("アストレックスの上限 250 × 320 × 250mm　" +
        (over.length ? over.join("、") : "3辺とも上限以内。周囲の余裕を相談してください。"));
      line("NECスペーステクノロジーの対応寸法 " + nec.length + "例");
      nec.forEach((limits,i) => {
        const gaps = differ(limits);
        line(limits.map(number).join(" × ") + " mm" + (i >= 4 ? "（シュラウド有）" : "") +
          "　" + (gaps.length ? gaps.join("、") : "3辺とも数値内"));
      });
      line("寸法だけを照合し、向きは固定しています。配線や固定の余裕、熱条件、質量などは受託先と確認してください。");
    } else if (key === "estimate") {
      const {setup, piece, qty, repeat, lab:extra, renew} = params;
      const first = setup + piece * qty + extra, more = (repeat ? renew : 0) + piece * repeat;
      result.textContent = "試作" + qty + "個　" + yen(first);
      line("準備 " + yen(setup) + " ＋ 製造 " + yen(piece * qty) + " ＋ 外部試験など " + yen(extra));
      if (repeat) {
        line("追加" + repeat + "個　" + yen(more) + "（再準備など " + yen(renew) + "を含む）");
        line("合計" + (qty + repeat) + "個　" + yen(first + more));
      } else if (renew) line("追加0個のため、追加時の費用は含めていません。");
      line("入力した費用のみの合計です。利益や税の加算はしていません。");
    } else if (key === "cashflow") {
      const {material, middle, work, test} = params;
      const total = material + work + test, peak = Math.max(material, total - middle);
      result.textContent = "最大の立替額　" + man(peak);
      line("中間入金がない場合は " + man(total) + "。差は " + man(total - peak) + "です。");
      line("各時点の不足額　① " + man(material) + " → ② " + man(Math.max(0,material - middle)) +
        " → ③ " + man(Math.max(0,material + work - middle)) + " → ④ " + man(Math.max(0,total - middle)));
      line("最後の入金は④の後を想定しています。中間入金は契約額の範囲で入力してください。");
    } else if (key === "hours") {
      const {qty, prep, work, update, insp} = params;
      const machine = qty * (work + prep) + update;
      result.textContent = "加工機の占有　" + number(machine) + "時間";
      line("（正味加工 " + number(work) + " ＋ 段取りなど " + number(prep) + "）× " + qty + "台 ＋ 改訂 " + number(update));
      line("別工程の検査は " + number(qty * insp) + "時間。測定の待ち時間や外注の往復日数は含みません。");
    } else if (key === "mass") {
      const {target, used, reserve} = params;
      const frame = Number(one("[data-frame]",box).value);
      const rest = target - frame - used - reserve;
      result.textContent = rest > 0 ? "あと " + number(rest) + "g" : rest === 0 ? "残り 0g" : "上限を " + number(-rest) + "g 超過";
      line("上限 " + number(target) + " − 構体 " + number(frame) + " − 機器など " + number(used) + " − 予備 " + number(reserve) + "（g）");
      line("予備を除く合計は " + number(used + frame) + "g。質量だけの試算です。");
    } else if (key === "resolution") {
      const {x,y,res} = params;
      const unit = n => n < .01 ? "0.01未満" : number(n);
      result.textContent = "横 " + unit(x/res) + " × 縦 " + unit(y/res) + " 画素相当";
      line("各辺を1画素の幅 " + number(res) + "m で割った概算です。向きや画素境界、影、雲などで見え方は変わります。");
      if (Math.min(x,y) < res) line("短い辺は1画素より小さくなります。");
      for (const btn of all("[data-res]",box)) btn.setAttribute("aria-pressed", Number(btn.dataset.res) === res ? "true" : "false");
    }
  }
  for (const box of all("[data-calculator]")) {
    box.addEventListener("input", () => calculate(box));
    box.addEventListener("change", () => calculate(box));
    for (const btn of all("[data-res]",box)) btn.addEventListener("click", () => {
      one("[data-value=res]",box).value = btn.dataset.res;
      calculate(box);
    });
    one("[data-turn]", box)?.addEventListener("click", () => {
      const w = one("[data-value=width]", box), d = one("[data-value=depth]", box);
      [w.value, d.value] = [d.value, w.value];
      calculate(box);
    });
    one("[data-calc-reset]",box).addEventListener("click", () => {
      for (const f of all("input",box)) {
        if (f.type === "checkbox") f.checked = f.defaultChecked;
        else f.value = f.defaultValue;
        f.removeAttribute("aria-invalid");
      }
      for (const s of all("select",box)) s.selectedIndex = Math.max(0, [...s.options].findIndex(o => o.defaultSelected));
      calculate(box);
    });
    calculate(box);
  }
  const range = one("[data-noto]");
  if (range) {
    const swipe = () => {
      const images = one(".noto-images");
      images.style.setProperty("--cut", range.value + "%");
      const labels = all("span", images);
      const edge = images.clientWidth * Number(range.value) / 100;
      labels[0].style.visibility = edge < labels[0].offsetWidth + 10 ? "hidden" : "visible";
      labels[1].style.visibility = images.clientWidth - edge < labels[1].offsetWidth + 10 ? "hidden" : "visible";
      range.setAttribute("aria-valuetext", "2022年 " + range.value + "%、2024年 " + (100 - Number(range.value)) + "%");
    };
    range.addEventListener("input", swipe);
    window.addEventListener("resize", swipe);
    swipe();
  }
})();
/* 商談シート。入力欄とは別に印刷用の文字列を用意し、スクロール中の行も印刷する。 */
(() => {
  const {one, all, el} = Uchu;
  const sheet = one("[data-worksheet]");
  if (!sheet) return;
  const fields = all("textarea", sheet), state = one(".work-status", sheet);
  const rows = () => fields.map(f => [f.dataset.label, f.value.trim()]);
  const title = one("h3", sheet).textContent;
  const root = el("section", "", "proposal-paper");
  root.setAttribute("aria-hidden","true");
  document.body.append(root);
  const prepare = () => {
    root.replaceChildren(el("h1", title));
    const dl = el("dl");
    for (const [label, value] of rows()) dl.append(el("dt", label), el("dd", value || "　"));
    root.append(dl, el("footer", "作成用紙　UCHU　uchu.monster" + location.pathname));
  };
  one("[data-proposal-print]", sheet).addEventListener("click", () => {
    prepare();
    document.body.classList.add("print-proposal");
    window.print();
  });
  window.addEventListener("afterprint", () => {
    document.body.classList.remove("print-proposal");
    root.replaceChildren();
  });
  one("[data-proposal-save]", sheet).addEventListener("click", () => {
    const a = el("a");
    const text = [title, ...rows().map(([key, value]) => "【" + key + "】\n" + value)].join("\n\n") + "\n";
    a.href = URL.createObjectURL(new Blob(["\ufeff" + text], {type:"text/plain;charset=utf-8"}));
    a.download = sheet.dataset.worksheet === "worksheet" ? "uchu-proposal.txt" : "uchu-" + sheet.dataset.worksheet + ".txt";
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    state.textContent = "保存先を確認してから画面を閉じてください。";
  });
  one("[data-proposal-clear]", sheet).addEventListener("click", () => {
    if (fields.some(f => f.value) && !confirm("記入内容をすべて消しますか？")) return;
    for (const f of fields) f.value = "";
    root.replaceChildren();
    state.textContent = "記入内容を消しました。";
    fields[0].focus();
  });
  for (const f of fields) f.addEventListener("input", () => { state.textContent = ""; });
})();
