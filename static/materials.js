/* 公表値と手元のメモは別々に管理し、記入値は保存・計測・送信しない。 */
(() => {
  "use strict";
  const {one, all, el} = Uchu;
  function quote(text) {
    const plain = text.replace(/[\r\n\t]+/g, " ").trim();
    const safe = /^[=+\-@＝＋－＠]/.test(plain) ? "'" + plain : plain;
    return '"' + safe.replaceAll('"','""') + '"';
  }
  for (const pane of all("[data-material]")) {
    const buttons = all("[data-mode]", pane), save = one("[data-out]", pane);
    const cols = all("[data-letter]", pane);
    const heading = one("h3", pane);
    const note = one(".material-notice", pane), sources = one("tfoot", pane);
    const status = one("[role=status]", pane);
    const rows = all("[data-row]", pane).map(row => ({
      row, key:row.dataset.row, label:one("th span", row),
      inputs:all("textarea", row), values:all("td span", row)
    }));
    let memo = false;
    function compare() {
      let unknown = 0, diff = 0;
      const result = [];
      for (const {row, key, label, inputs, values} of rows) {
        if (row.hidden) continue;
        const [a, b] = memo ? inputs.map(x => x.value.trim().replace(/[\r\n\t]+/g, " ")) : values.map(x => x.textContent);
        if (memo) inputs.forEach(field => {field.parentElement.dataset.note = field.value;});
        const state = !a || !b ? "未記入" : a === b ? "同じ" : "差あり";
        if (state === "未記入") unknown++;
        if (state === "差あり") diff++;
        row.classList.toggle("varies", state === "差あり");
        if (label.textContent !== state) label.textContent = state;
        result.push([key, a, b, state]);
      }
      const text = ["同じ " + (result.length - diff - unknown), "差あり " + diff, "未記入 " + unknown].join("　");
      if (status.textContent !== text) status.textContent = text;
      return result;
    }
    function select(mode) {
      memo = mode === "memo";
      heading.textContent = memo ? heading.dataset.memo : heading.dataset.sample;
      one("[data-memo-only]", pane).hidden = !memo;
      for (const b of buttons) b.setAttribute("aria-pressed", String(mode === b.dataset.mode));
      for (const col of cols) col.textContent = memo ? col.dataset.letter : col.dataset.name;
      for (const {inputs, values} of rows) {
        inputs.forEach(x => { x.hidden = !memo; });
        values.forEach(x => { x.hidden = memo; });
        if (!memo) inputs.forEach(x => { delete x.parentElement.dataset.note; });
      }
      sources.hidden = memo;
      note.hidden = !memo;
      save.textContent = memo ? "記入した表をCSVで保存 ↓" : "公表例をCSVで保存 ↓";
      compare();
    }
    buttons.forEach(b => b.addEventListener("click", () => select(b.dataset.mode)));
    pane.addEventListener("input", compare);
    save.addEventListener("click", () => {
      const data = [
        ["確認項目", ...cols.map(x => x.textContent), "表記の比較"],
        ...compare()
      ];
      if (!memo) {
        data.push(["出典", ...all("a", sources).map(x => x.href), ""]);
        data.push(["資料確認日", pane.dataset.checked, pane.dataset.checked, ""]);
      }
      data.push(["項目の説明", location.origin + location.pathname + "#" + pane.dataset.material, "", ""]);
      data.push(["注意", one(".material-help", pane).textContent, "", ""]);
      const blob = new Blob(["\ufeff",data.map(r=>r.map(quote).join(",")).join("\r\n"),"\r\n"],
        {type:"text/csv;charset=utf-8"});
      const link = el("a");
      link.download = "uchu-" + pane.dataset.material + (memo ? "-memo" : "-sample") + ".csv";
      link.href = URL.createObjectURL(blob);
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    });
    const article = pane.closest("article");
    const clearPrint = () => {
      document.body.classList.remove("print-material");
      article.classList.remove("print-this");
    };
    one("[data-material-print]", pane).addEventListener("click", () => {
      compare();
      document.body.classList.add("print-material");
      article.classList.add("print-this");
      window.print();
    });
    window.addEventListener("afterprint", clearPrint);
    window.addEventListener("pageshow", clearPrint);
    select("sample");
    window.addEventListener("pageshow", compare);
  }
})();
