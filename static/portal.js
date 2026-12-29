/* サイト内検索。文字列はページ内と静的な索引だけで照合する。 */
(() => {
  "use strict";
  const one = (q, root = document) => root.querySelector(q);
  const all = (q, root = document) => Array.from(root.querySelectorAll(q));
  function el(tag, value, cls) {
    const item = document.createElement(tag);
    if (cls) item.className = cls;
    if (value) item.textContent = value;
    return item;
  }
  function track(event, data = {}) {
    if (typeof window.gtag === "function") window.gtag("event", event, data);
  }
  function norm(t) {
    return t.normalize("NFKC").toLowerCase()
      .replace(/[ぁ-ゖ]/g, c => String.fromCharCode(c.charCodeAt(0) + 96))
      .replace(/[‐‑‒–—－]/g, "-")
      .replace(/(\d),(?=\d{3}(?!\d))/g, "$1")
      .replace(/(\d)\.0+(?!\d)/g, "$1")
      // 空白を挟んで並ぶ数値は別の仕様。NEMA17 と 0.237Nm が連結しないようにする。
      .replace(/(\d)\s+(?=\d)/g, "$1、")
      .replace(/[\s・·⋅/|｜\-()（）]/g, "")
      .replace(/(^|[^0-9])\.|\.(?![0-9])/g, "$1")
      .replace(/ネジ/g, "螺子").replace(/バネ/g, "発条").replace(/発條/g, "発条")
      .replace(/打チ?上ゲ|打上/g, "打上").replace(/見積リ|見積モリ/g, "見積")
      .replace(/メッキ/g, "鍍金").replace(/カーボン繊維/g, "炭素繊維")
      .replace(/アルミニウム/g, "アルミ");
  }
  function terms(query) {
    return query.trim().normalize("NFKC")
      .replace(/(\d),(?=\d{3}(?!\d))/g, "$1")
      .replace(/\b(PBR|SAPJ|ASXB|MBF|HA|TA|MTX|NZ|CWS|ARW)\s+(?=\d)/gi,"$1")
      .replace(/(\d)\s+(?=(?:mm|cm|mAh|V|Ω|g|kg|W|MHz|GHz|mN|mNm|Nmm|Nms|Nm)\b)/gi,"$1")
      .split(/[\s、，,]+/).map(norm)
      .map(t => t === "宇宙部品" ? "部品" : t === "衛星部品" ? "衛星 部品" : t)
      .flatMap(t => t.split(" ")).filter(Boolean);
  }
  function match(text, words) {
    return words.every(w => {
      if (!/^\d/.test(w)) return text.includes(w);
      // 5mm と 15mm、1.5mm を区別する。型番の一部や数字だけでも探せる。
      for (let i = text.indexOf(w); i !== -1; i = text.indexOf(w, i + 1)) {
        if (i === 0 || !/[\d.]/.test(text.charAt(i - 1))) return true;
      }
      return false;
    });
  }

  const toggle = one(".nav-toggle"), nav = one("#sidebar"), shade = one(".menu-shade");
  const narrow = window.matchMedia("(max-width: 1000px)");
  function menu(open, focus) {
    open = narrow.matches && open;
    nav.classList.toggle("open", open);
    nav.inert = narrow.matches && !open;
    shade.hidden = !open;
    one(".main-col").inert = open;
    toggle.setAttribute("aria-expanded", String(open));
    document.documentElement.classList.toggle("nav-active", open);
    if (focus) (open ? one("[data-nav-close]") : toggle).focus({preventScroll: true});
  }
  menu(false);
  narrow.addEventListener("change", () => menu(false));
  toggle.addEventListener("click", () => menu(true, true));
  [shade, one("[data-nav-close]")].forEach(b => b.addEventListener("click", () => menu(false, true)));
  nav.addEventListener("click", e => {
    if (e.target.closest("a") && narrow.matches) menu(false);
  });
  all(".side-nav a.on").forEach(a => a.setAttribute("aria-current", "page"));
  all("dialog.sheet").forEach(d => {
    one("[data-close]", d).addEventListener("click", () => d.close());
    d.addEventListener("click", e => {
      const box = d.getBoundingClientRect();
      if (e.target === d && (e.clientX < box.left || e.clientX > box.right ||
          e.clientY < box.top || e.clientY > box.bottom)) d.close();
    });
    d.addEventListener("close", () => {
      if (d._returnTo && d._returnTo.isConnected && !d._returnTo.hidden)
        d._returnTo.focus({preventScroll: true});
    });
  });
  all("[data-print]").forEach(b => b.addEventListener("click", () => window.print()));
  const root = one("[data-search-root]"), sheet = one(".search-sheet");
  const input = one("#global-query"), results = one("#search-results");
  const report = one(".search-report [role=status]"), list = one(".search-body");
  let index, generation = 0, group = "";
  function hideSearch() {
    generation++;
    results.hidden = true;
    if (sheet?.open) sheet.close();
  }
  function loadIndex() {
    if (!index) index = fetch(root.dataset.index, {credentials: "omit"}).then(r => {
      if (!r.ok) throw Error("検索データを取得できません");
      return r.json();
    }).then(rows => rows.map(([type, name, path, detail, extra, end]) => ({
      type, name, path, detail, end, title: norm(name), key: norm([name, detail, extra].join(" "))
    }))).catch(err => { index = null; throw err; });
    return index;
  }
  function groupLinks(rows, words) {
    const types = new Map();
    for (const row of rows) {
      if (row.end && Date.parse(row.end) <= Date.now()) continue;
      if (!match(row.key, words)) continue;
      const score = (row.title === words.join("") ? 50 : 0) + words.filter(w => row.title.includes(w)).length * 5;
      if (!types.has(row.type)) types.set(row.type, []);
      types.get(row.type).push({...row, score});
    }
    for (const arr of types.values()) arr.sort((a, b) => b.score - a.score);
    return Array.from(types).sort((a, b) => b[1][0].score - a[1][0].score);
  }
  async function search() {
    const now = ++generation, words = terms(input.value);
    results.hidden = false;
    list.replaceChildren();
    if (!words.length) {
      report.textContent = "よく使うキーワード";
      const links = el("div", "", "term-links");
      for (const term of ["衛星 部品", "技術提案", "JAXA 公募", "熱真空試験", "H3", "福岡"]) {
        const b = el("button", term, "chip");
        b.type = "button";
        b.addEventListener("click", () => showSearch(term));
        links.append(b);
      }
      list.append(links);
      return;
    }
    report.textContent = "検索中…";
    let rows;
    try { rows = await loadIndex(); }
    catch {
      if (now === generation) report.textContent = "読み込めませんでした。下の一覧からも探せます。";
      return;
    }
    if (now !== generation) return;
    const sections = groupLinks(rows, words);
    const count = sections.reduce((n, [, entries]) => n + entries.length, 0);
    report.textContent = count ? count + "件見つかりました" : "該当する情報がありません";
    if (!count) {
      list.append(el("p", "単語を減らすか、会社名や製品名の一部で検索してみてください。", "no-search"));
      return;
    }
    const selectGroup = (value) => {
      group = value;
      search().then(() => { input.focus({preventScroll: true}); });
    };
    if (group) {
      const back = el("button", "← 検索結果に戻る", "reset-link");
      back.addEventListener("click", () => selectGroup(""));
      list.append(back);
    }
    for (const [type, entries] of sections) {
      if (group && group !== type) continue;
      const section = el("section"), label = el("h3", type + "　" + entries.length + "件");
      section.append(label);
      for (const item of entries.slice(0, group || sections.length === 1 ? entries.length : 3)) {
        const link = el("a", "", "search-hit");
        link.href = item.path;
        link.append(el("strong", item.name), el("span", item.detail));
        link.addEventListener("click", () => {
          track("portal_result", {content_type: type});
          hideSearch();
          if (location.pathname === link.pathname && link.hash === location.hash && link.hash)
            window.dispatchEvent(new Event("hashchange"));
        });
        section.append(link);
      }
      if (!group && sections.length > 1 && entries.length > 3) {
        const more = el("button", type + " " + entries.length + "件をすべて見る →", "reset-link");
        more.addEventListener("click", () => selectGroup(type));
        section.append(more);
      }
      list.append(section);
    }
    list.scrollTop = 0;
  }
  function showSearch(term) {
    const mobileNav = nav.classList.contains("open");
    if (mobileNav) menu(false, true);
    if (sheet && !sheet.open) {
      sheet._returnTo = document.activeElement;
      sheet.showModal();
    }
    if (typeof term === "string") input.value = term;
    input.focus({preventScroll: !!sheet});
    if (!sheet) root.scrollIntoView({block: "nearest"});
    group = "";
    search();
  }
  all("[data-search-open]").forEach(b => b.addEventListener("click", () => showSearch()));
  all("[data-term]").forEach(b => b.addEventListener("click", () => showSearch(b.dataset.term)));
  input.addEventListener("input", () => { group = ""; search(); });
  input.addEventListener("focus", () => { if (input.value) search(); });
  input.addEventListener("click", () => { if (results.hidden) search(); });
  one("[data-submit-search]").addEventListener("click", () => showSearch());
  one("[data-dismiss-search]").addEventListener("click", () => { if (!sheet) input.focus(); hideSearch(); });
  root.addEventListener("keydown", async e => {
    if (e.isComposing) return;
    if (e.target === input && e.key === "Enter") {
      e.preventDefault();
      if (results.hidden) await search();
      one(".search-hit", list)?.focus();
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    e.preventDefault();
    if (results.hidden) await search();
    const hits = [input, ...all(".search-hit", list)];
    const i = hits.indexOf(document.activeElement);
    hits[(i + hits.length + (e.key === "ArrowDown" ? 1 : -1)) % hits.length].focus();
  });
  document.addEventListener("keydown", e => {
    if (e.isComposing) return;
    if (e.key === "Escape") {
      if (nav.classList.contains("open")) menu(false, true);
      else if (!sheet && !results.hidden) { input.focus(); hideSearch(); }
    }
    if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !one("dialog[open]") &&
        !e.target.closest("input,select,textarea,[contenteditable=true]")) {
      e.preventDefault(); showSearch();
    }
  });
  if (!sheet) {
    document.addEventListener("pointerdown", e => { if (!root.contains(e.target)) hideSearch(); });
    document.addEventListener("focusin", e => { if (!root.contains(e.target)) hideSearch(); });
  }
  window.Uchu = {one, all, el, norm, terms, match, showSearch, track};
})();
