/* 公式資料の寸法・圧力・温度・周波数・質量と端末内で照合する。 */
(() => {
  "use strict";
  const {one, all, searchKey} = Uchu;
  const root = one("[data-labs]"), heat = root.dataset.labs === "thermal-vacuum";
  const route = one("[data-cf-route]");
  const limits = all("[data-limit]"), pUnit = one("[data-p-unit]"), tUnit = one("[data-t-unit]");
  const numbers = all("[data-number]"), quantities = all("[data-quantity]");
  const wave = one("[data-wave]"), dir = one("[data-direction]"), turn = one("[data-turn]");
  const priced = one("[data-with-rates]"), calc = one("[data-pricing]"), only = one("[data-fit-only]");
  const summary = one("[data-fit-count]"), error = one("[data-lab-error]");
  const value = (card, q) => one(q, card).textContent.trim();
  const numberText = n => n.toLocaleString("ja-JP", {maximumFractionDigits: 4});
  const yen = n => numberText(n) + "円";
  const group = v => v == null ? "指定なし" : numberText(v);
  const data = {input:"", charge:{}, warning:""};
  const stateText = {ok:"数値の範囲内", review:"個別照会", out:"範囲外"};
  let refresh;

  function item(card, name, pick) {
    const spec = JSON.parse(card.dataset.spec);
    const brand = value(card, "[data-brand]");
    const mode = card.dataset.route;
    const office = value(card, "[data-location]");
    const specs = all(".lab-facts dt", card).map(dt => {
      const content = dt.nextElementSibling;
      const pieces = [content.firstChild.textContent.trim(), ...all("li", content).map(li => li.textContent)];
      return [dt.textContent, pieces.join(" / ")];
    });
    const memo = value(card, "[data-ask]"), refs = all("[data-ref]", card);
    const key = searchKey([brand, name, mode, office, memo, ...specs.flat(), card.dataset.alias, heat ? "熱真空試験" : "振動試験"].join(" "));
    const costSelect = one("[data-cost-choice]", card);
    const result = {card, name, pick, key, brand, mode, office, specs, memo, refs, spec, costSelect};
    if (costSelect) costSelect.addEventListener("change", () => {
      pricing(result);
      if (result.quickFee) result.quickFee.textContent = result.price || result.specs[3][1];
    });
    return result;
  }

  function read(input, whole = false) {
    const v = input.value.normalize("NFKC").trim();
    const numeric = /^(\d+|\d{1,3}(,\d{3})+)(\.\d{1,4})?$/.test(v);
    const x = !v && !whole ? null : numeric ? Number(v.replace(/,/g, "")) : NaN;
    const invalid = x !== null && (!Number.isFinite(x) || (whole ? !Number.isInteger(x) || x < 1 || x > 9999 :
      x > 10000000 || x < 0 || x === 0 && (heat || input === numbers[2])));
    if (invalid) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    return invalid ? NaN : x;
  }

  const pascals = (value, unit) => unit === "Torr" ? value * (101325 / 760) : value;
  const precision = n => String(Number(n.toPrecision(7)));
  const degrees = n => Math.round(n * 10000) / 10000;
  function readLimits() {
    const out = {notes:[], warning:"", nonempty:false};
    const conversions = [];
    let count = 0;
    const mark = (i,msg) => {
      i.setAttribute("aria-invalid", "true");
      if (!out.warning) out.warning = msg;
    };
    for (const i of limits) {
      const k = i.dataset.limit;
      i.removeAttribute("aria-invalid");
      out[k] = null;
      let v = i.value.normalize("NFKC").trim().replace(/−/g, "-");
      if (!v) continue;
      count++;
      if (k === "pressure") {
        v = v.replace(/\s*[×x*]\s*10\s*\^?\s*([+-]?\d+)$/i, "e$1");
        const p = Number(v);
        if (!/^\+?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d{1,2})?$/i.test(v) || !Number.isFinite(p) || p <= 0 || p > 10000000) {
          mark(i, "到達圧力は0より大きく1,000万以下の数で入力してください。例　1e-4");
          continue;
        }
        const unit = pUnit.value;
        out.pressure = pascals(p, unit);
        out.notes.push("到達圧力 " + String(p) + " " + unit + " 以下");
        conversions.push("到達圧力　約" + (unit === "Pa" ? precision(p / pascals(1,"Torr")) + " Torr" : precision(out.pressure) + " Pa"));
      } else if (k === "mass") {
        const m = read(i);
        if (!Number.isFinite(m)) mark(i, "質量は0より大きく1,000万以下の数で入力してください。小数第4位まで使えます。");
        else {
          out.mass = m;
          out.notes.push("質量 " + numberText(m) + " kg");
        }
      } else {
        const c = Number(v), kelvin = tUnit.value === "K";
        const x = kelvin ? degrees(c - 273.15) : c;
        if (!/^[+-]?(?:\d+(?:\.\d{1,4})?|\.\d{1,4})$/.test(v) || x < -273.15 || c > 10000000) {
          mark(i, "温度は絶対零度（−273.15℃、0 K）以上、1,000万以下の数で入力してください。小数第4位まで使えます。");
          continue;
        }
        out[k] = x;
        const label = k === "low" ? "最低温度 " : "最高温度 ";
        out.notes.push(label + numberText(c) + (kelvin ? " K" : "℃"));
        conversions.push(label + (kelvin ? numberText(x) + "℃" : numberText(degrees(x + 273.15)) + " K"));
      }
    }
    if (out.low != null && out.high != null && out.low > out.high)
      mark(one('[data-limit="high"]'), "最高温度は最低温度以上にしてください。");
    out.nonempty = count > 0;
    one("[data-extra-count]").textContent = count ? "（" + count + "項目入力中）" : "";
    const status = one("[data-converted]");
    status.hidden = !!out.warning || !conversions.length;
    status.textContent = status.hidden ? "" : conversions.join("　／　");
    return out;
  }

  function vacuum(spec, entries) {
    const {pressure, low, high, mass} = data.extra;
    const results = [];
    let fit;
    if (entries[0] != null) {
      const result = dimensions(spec, entries);
      results.push(result);
      fit = result[2];
    }
    if (pressure != null) {
      if (!spec.pressure) results.push(["review","到達圧力は照会"]);
      else {
        const pa = pascals(...spec.pressure);
        const ok = pa <= pressure;
        results.push([ok ? "ok" : "out", "到達圧力 " + precision(pa) + " Pa" + (ok ? "（上限以下）" : "（上限超過）")]);
      }
    }
    if (low != null || high != null) {
      if (!spec.temperature) results.push(["review","温度の制御範囲は照会"]);
      else {
        const [min, max, name] = spec.temperature;
        const ok = [low,high].every(x => x == null || min <= x && x <= max);
        results.push([ok ? "ok" : "out",name + " " + min + "〜" + max + "℃" + (ok ? "" : "（範囲外）")]);
      }
    }
    if (mass != null) {
      if (!spec.load) results.push(["review","質量上限は照会"]);
      else {
        const [max, name] = spec.load;
        results.push([mass <= max ? "ok" : "out", name + " 最大" + numberText(max) + " kg" + (mass <= max ? "" : "（超過）")]);
      }
    }
    const status = ["out","review","ok"].find(s => results.some(([state]) => state === s));
    return [status, results.map(r => r[1]).join("、"), status === "out" ? null : fit];
  }

  function collect() {
    const entries = numbers.map(i => read(i));
    const [a,b,h] = entries, hasNumbers = entries.some(v => v !== null);
    const extras = heat ? readLimits() : null;
    const any = hasNumbers || extras?.nonempty;
    const invalid = entries.findIndex(Number.isNaN);
    let warning = "";
    if (invalid >= 0) {
      numbers[invalid].setAttribute("aria-invalid", "true");
      warning = "寸法・質量は正の数、周波数は0以上の数で入力してください（小数第4位まで、上限1,000万）。";
    } else if (hasNumbers && heat && entries.includes(null)) {
      warning = "幅・奥行・高さの3辺がそろうと照合できます。";
    } else if (extras?.warning) {
      warning = extras.warning;
    } else if (!heat && a != null && b != null && a > b) {
      warning = "最高周波数は最低周波数以上にしてください。";
      numbers[1].setAttribute("aria-invalid", "true");
    }
    error.textContent = warning;
    error.hidden = !warning;
    const valid = any && !warning;
    only.disabled = !valid;
    if (!valid) only.checked = false;
    data.warning = warning;
    data.input = !valid ? "" : heat ?
      [hasNumbers ? "幅 × 奥行 × 高さ　" + entries.map(numberText).join(" × ") + " mm（" + (turn.checked ? "水平90度回転も可" : "向き固定") + "）" : "", ...extras.notes].filter(Boolean).join("、") :
      [wave.value, dir.value, a === null ? "" : "最低" + group(a) + " Hz", b === null ? "" : "最高" + group(b) + " Hz",
        h === null ? "" : "搭載質量 " + group(h) + " kg"].filter(Boolean).join("、");
    one("[data-cost-form]").hidden = !calc.checked;
    const costError = one("[data-price-error]");
    data.charge = {};
    if (calc.checked) quantities.forEach(i => { data.charge[i.dataset.quantity] = read(i,true); });
    costError.hidden = !Object.values(data.charge).some(Number.isNaN);
    costError.textContent = costError.hidden ? "" : "有料時間と予約日数はそれぞれ1〜9,999の整数で入力してください。";
    data.extra = extras;
    return valid ? entries : null;
  }

  function dimensions({sizes}, [width,depth,height]) {
    if (!sizes) return ["review", "供試体の3辺を照会"];
    const fitting = (x, y) => sizes.filter(([w,d,h]) => x <= w && y <= d && height <= h);
    const direct = fitting(width, depth);
    const rotated = turn.checked ? fitting(depth, width) : [];
    const accepted = new Set([...direct, ...rotated]);
    if (!accepted.size) {
      const gaps = [width,depth,height].map((v,i) => v - sizes[0][i]);
      const detail = sizes.length === 1 && !turn.checked ?
        gaps.map((g,i) => g > 0 ? ["幅","奥行","高さ"][i] + "が" + numberText(g) + " mm超過" : "").filter(Boolean).join("、") :
        "3辺を満たす掲載寸法なし";
      return ["out", detail];
    }
    return ["ok", (direct.length && direct.length === accepted.size ? "入力した向きで" : direct.length ? "回転を含めて" : "幅・奥行の入れ替えで") +
      (sizes.length === 1 ? "照合" : accepted.size + "区分が候補"), sizes.map(s => accepted.has(s))];
  }

  function compareBands(spec, [a,b,m]) {
    const kg = Array.isArray(spec.kg) ? spec.kg[dir.selectedIndex] : spec.kg;
    let hz = spec.hz;
    for (const choice of [wave,dir]) if (hz && hz.some(Array.isArray)) hz = hz[choice.selectedIndex];
    const [lo,hi] = hz || [];
    const failures = [], uncertain = [];
    const check = (x,low,high,label) => {
      if (x == null) return;
      const over = high != null && (x > high || label !== "搭載質量" && spec.exclusive && x === high);
      if (low != null && x < low || over) failures.push(label);
      else if (low == null || high == null) uncertain.push(label);
    };
    check(a,lo,hi,"最低周波数");
    check(b,a == null ? lo : 0,hi,"最高周波数");
    check(m,0,kg,"搭載質量");
    if (failures.length) return ["out", failures.join("・") + "が公表範囲外" + (uncertain.length ? "、" + uncertain.join("・") + "は個別照会" : "")];
    if (uncertain.length) return ["review", uncertain.join("・") + "を照会"];
    return ["ok", "取付台と加振条件は個別確認"];
  }

  function vibration(spec, entries) {
    if (spec.axis != null && dir.selectedIndex !== spec.axis) return ["review", "選んだ方向の可否を照会"];
    if (spec.wave != null && wave.selectedIndex !== spec.wave) return ["review", "選んだ波形の可否を照会"];
    if (!spec.mounts) return compareBands(spec, entries);
    // 方向・波形自体の上限がある場合、取付方向不明の治具よりも優先する。
    if (spec.hz) {
      const overall = compareBands(spec, entries);
      if (overall[0] === "out") return overall;
    }
    const candidates = spec.mounts.filter(x => (x.axis == null || x.axis === dir.selectedIndex) && (x.wave == null || x.wave === wave.selectedIndex));
    const kg = Array.isArray(spec.kg) ? spec.kg[dir.selectedIndex] : spec.kg;
    if (kg != null && entries[2] != null && entries[2] > kg) return ["out","装置の最大搭載質量を超過"];
    if (!candidates.length) {
      if (kg != null && entries[0] == null && entries[1] == null) return ["ok", "搭載上限のみ照合。周波数は個別確認"];
      return ["review", "選んだ方向・波形の仕様を照会"];
    }
    const results = candidates.map(mount => {
      const [status, reason] = compareBands(mount, entries);
      if (mount.axis == null && status !== "out") {
        return {mount,status:"review",reason:status === "ok" ? "加振方向を照会" : "加振方向と" + reason};
      }
      return {mount,status,reason};
    });
    const matching = results.filter(x => x.status === "ok");
    const partial = results.filter(x => x.status === "review");
    const prefix = dir.value + "・";
    if (matching.length) return ["ok",prefix + matching.map(x => x.mount.name).join("、"),spec.mounts.map(m => matching.some(x => x.mount === m))];
    if (partial.length) {
      const first = partial[0], reasons = [...new Set(partial.map(x => x.reason))];
      return ["review", (first.mount.axis == null ? "" : prefix) +
        partial.map(x => x.mount.name).join("、") + (reasons.length === 1 ? "の" + reasons[0] : "の方向と取付条件を照会")];
    }
    return ["out",results.length === 1 ? results[0].reason : "掲載の取付台では全条件を同時に満たしません"];
  }

  function pricing(x) {
    x.price = "";
    if (!x.costSelect) return;
    const options = Array.from(x.costSelect.options), kinds = x.spec.rate_modes;
    let first = -1;
    options.forEach((option,i) => {
      const unsuitable = !!(route.value && kinds && kinds[i] !== route.value);
      option.hidden = option.disabled = unsuitable;
      if (!unsuitable && first === -1) first = i;
    });
    x.available = first !== -1;
    if (x.available && options[x.costSelect.selectedIndex]?.disabled !== false) x.costSelect.selectedIndex = first;
    const box = one("[data-price-box]", x.card);
    box.hidden = !calc.checked || !x.available;
    if (box.hidden) return;
    const [label,unit,rate,extra] = x.spec.rates[x.costSelect.selectedIndex];
    const qty = data.charge[unit === "日" ? "日" : "時間"], output = one("output", box);
    const ok = Number.isInteger(qty);
    let note = ok ? yen(rate) + " × " + numberText(qty) + unit + (extra ? " ＋ " + yen(extra) : "") + " ＝ " + yen(rate*qty+extra) :
      (unit === "日" ? "予約日数" : "有料時間") + "を確認してください。";
    if (ok && unit === "回") note = qty > 4 ? "1回4時間の範囲を超えます。窓口にご相談ください。" : qty + "時間・1回分 " + yen(rate);
    if (ok && unit === "4時間") note = qty + "時間分　" + yen(rate) + " × " + Math.ceil(qty/4) + "区分 ＝ " + yen(rate*Math.ceil(qty/4));
    if (ok && x.spec.step && extra) note = "初めの1時間 " + yen(rate+extra) + " ＋ " + yen(rate) + " × " + (qty-1) + "時間 ＝ " + yen(rate*qty+extra);
    if (ok && x.spec.after && qty > x.spec.after.hours) {
      const first = x.spec.after.hours, over = qty - first, later = x.spec.after.rates[x.costSelect.selectedIndex];
      note = yen(rate) + " × " + first + "時間 ＋ " + yen(later) + " × " + numberText(over) + "時間" +
        (extra ? " ＋ " + yen(extra) : "") + " ＝ " + yen(first * rate + over * later + extra);
    }
    if (ok && x.spec.maxHours && qty > x.spec.maxHours) {
      note = "公表早見表の" + x.spec.maxHours + "時間を超えます。複数日の利用料は個別に照会してください。";
    }
    output.textContent = note;
    x.price = ok ? label + "　" + note : "試算保留";
  }

  function filter(cards, hits) {
    const entries = collect();
    for (const x of cards) {
      const output = one("[data-assess]", x.card);
      const [status,detail,valid] = !entries ? [] : heat ? vacuum(x.spec, entries) : vibration(x.spec, entries);
      x.status = status;
      x.label = status ? stateText[status] + "　" + detail : "";
      output.hidden = !status;
      output.textContent = x.label;
      if (status) output.dataset.state = status;
      all(".lab-dims li, .mounts li", x.card).forEach((li,i) => {
        li.classList.toggle("possible", !!valid?.[i]);
        if (valid?.[i]) li.setAttribute("aria-label", "範囲内 " + li.textContent);
        else li.removeAttribute("aria-label");
      });
      pricing(x);
      if (x.quickFee) x.quickFee.textContent = x.price || x.specs[3][1];
    }
    hits = hits.filter(c => (!priced.checked || c.card.dataset.quoted === "1") && (!calc.checked || c.available));
    summary.hidden = !entries;
    if (entries) {
      const counts = Object.keys(stateText).map(k => [stateText[k], hits.filter(c => c.status === k).length]);
      summary.replaceChildren(...counts.map(([label,n]) => Uchu.el("span", label + " " + n + "件")));
      if (only.checked) hits = hits.filter(c => c.status === "ok");
    }
    return hits;
  }

  function record(x) {
    const {card,name,mode,office,brand,refs,specs,memo} = x;
    return [
      ["設備・サービス",name,location.origin + location.pathname + "#" + card.id],
      ["機関・会社",brand],
      ["地域",office],
      ["利用方法",mode.replace(/ /g,"・")],
      ...(data.input ? [["条件",data.input],["数値の照合",x.label]] : data.warning ? [["照合","入力未完了"]] : []),
      ...specs,
      ...(!heat ? [["取付台ごとの仕様",all(".mounts li",card).map(v => v.textContent.trim().replace(/\s+/g," ")).join(" / ") || "仕様欄を参照"]] : []),
      ...(calc.checked ? [["試算の小計",x.price || "試算対象外"]] : []),
      ["確認事項",memo],
      ["公式資料",refs[0].textContent,refs[0].href],
      ["相談・利用",brand + " ↗",one("[data-contact]",card).href],
      ["資料確認日",card.dataset.checked]
    ];
  }

  function compose(x) {
    const kind = heat ? "熱真空試験" : "振動試験";
    const result = x.status === "out" ? "公表範囲から外れる項目があります。代替となる設備や方法も教えていただけますか。" :
      "下記の試験の可否と、事前に必要な情報をご教示いただけますか。";
    return [
      "件名　" + kind + "の相談（" + x.name + "）", "",
      (x.brand.startsWith("JAXA") ? "オリックス・レンテック" : x.brand) + "　ご担当者様", "",
      "［会社名・部署・氏名］と申します。", result,
      "希望設備　" + x.brand + "　" + x.name,
      "参照資料　" + x.refs[0].href, "",
      "試験の目的と対象　［部品名、目的、数量、試験規格］",
      "希望時期　［日程・予備日］",
      ...(data.input ? [data.input] : []),
      ...(x.price && x.price !== "試算保留" ? ["希望する利用区分　" + x.spec.rates[x.costSelect.selectedIndex][0]] : []),
      ...(heat ? [data.input ? "治具込みの外形・質量　［寸法、重量、固定方法、配線］" :
          "試験品と治具　［幅・奥行・高さ、質量、固定方法、配線］",
        "条件　［圧力、試験品の温度と測温位置、保持時間、サイクル数、発熱量］"] :
        ["試験品と治具　［外形、重心、固定、質量の内訳］",
        "加振条件　［" + (data.input ? "不足項目、" : "波形、方向、周波数、") + "試験レベル、時間、測定点数］"]),
      "ご依頼する作業　［準備、装置操作、計測、報告書などの分担］", "",
      "必要な手続き、空き日程と、準備・撤収を含む使用時間や料金の内訳をお知らせください。",
      "よろしくお願いいたします。"
    ].join("\n");
  }

  function resetInputs() {
    numbers.forEach(i => {i.value = "";});
    if (turn) {
      turn.checked = false;
      for (const input of limits) input.value = "";
      pUnit.selectedIndex = tUnit.selectedIndex = 0;
    }
    if (wave) wave.selectedIndex = dir.selectedIndex = 0;
    only.checked = false;
  }
  function clear(cards) {
    resetInputs(); calc.checked = priced.checked = false;
    quantities.forEach(i => {i.value = i.dataset.default; i.removeAttribute("aria-invalid");});
    for (const c of cards) if (c.costSelect) c.costSelect.selectedIndex = 0;
  }
  function listen(again) {
    refresh = again;
    for (const x of [...numbers, ...limits, ...quantities]) x.addEventListener("input", refresh);
    for (const x of [wave,dir,turn,priced,calc,only,pUnit,tUnit]) x?.addEventListener("change", refresh);
    one("[data-lab-sample]").addEventListener("click", () => {
      resetInputs();
      numbers.forEach(i => {i.value = i.dataset.demo;});
      if (turn) turn.checked = true;
      refresh();
    });
    one("[data-lab-reset]").addEventListener("click", () => { resetInputs(); refresh(); numbers[0].focus(); });
  }
  Uchu.labs = {item,filter,clear,listen,record,compose};
})();
