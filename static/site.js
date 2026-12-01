/* UCHU — メニュー、トップの写真、打ち上げまでの残り時間（依存なし） */
(function () {
  "use strict";

  // スマホ：左のメニューを開閉する（旧サイトと同じ動き）
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("sidebar");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (e) {
      if (!nav.classList.contains("open")) return;
      if (nav.contains(e.target) || toggle.contains(e.target)) return;
      nav.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    });
  }

  // トップの写真。手動で送った後は、再生ボタンを押すまで止めておく。
  function initPortalGallery(gallery) {
    const slides = Array.from(gallery.querySelectorAll(".portal-hero-photo"));
    const controls = gallery.querySelector("[data-slide-controls]");
    const playButton = controls.querySelector("[data-slide-toggle]");
    const status = gallery.querySelector("[data-slide-status]");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const delay = 8000;
    let current = 0;
    let playing = !reducedMotion.matches;
    let hovered = false;
    let focused = false;
    let timer;
    let swipe;

    function schedule() {
      window.clearTimeout(timer);
      if (playing && !hovered && !focused && !document.hidden) {
        timer = window.setTimeout(function () { move(1, false); }, delay);
      }
    }

    function setPlaying(value) {
      playing = value;
      playButton.setAttribute("aria-label", playing ? "写真の自動切り替えを止める" : "写真の自動切り替えを再開する");
      playButton.firstElementChild.textContent = playing ? "Ⅱ" : "▶";
      schedule();
    }

    function move(direction, manual) {
      const previous = slides[current];
      current = (current + direction + slides.length) % slides.length;
      const next = slides[current];
      previous.classList.remove("is-current");
      previous.setAttribute("aria-hidden", "true");
      previous.inert = true;
      next.classList.add("is-current");
      next.removeAttribute("aria-hidden");
      next.inert = false;
      if (manual) {
        status.textContent = (current + 1) + " / " + slides.length + "　" + next.querySelector("img").alt;
        setPlaying(false);
      } else {
        schedule();
      }
    }

    playButton.addEventListener("click", function () {
      if (!playing) focused = false;
      setPlaying(!playing);
    });
    controls.querySelector("[data-slide-prev]").addEventListener("click", function () { move(-1, true); });
    controls.querySelector("[data-slide-next]").addEventListener("click", function () { move(1, true); });
    gallery.addEventListener("pointerenter", function (event) {
      if (event.pointerType === "mouse") {
        hovered = true;
        schedule();
      }
    });
    gallery.addEventListener("pointerleave", function (event) {
      if (event.pointerType === "mouse") {
        hovered = false;
        schedule();
      }
    });
    gallery.addEventListener("focusin", function () {
      focused = true;
      schedule();
    });
    gallery.addEventListener("focusout", function (event) {
      focused = gallery.contains(event.relatedTarget);
      schedule();
    });
    gallery.addEventListener("pointerdown", function (event) {
      if (event.isPrimary && event.pointerType === "touch" && !event.target.closest("a, button")) {
        swipe = { x: event.clientX, y: event.clientY };
      }
    });
    gallery.addEventListener("pointercancel", function () { swipe = null; });
    gallery.addEventListener("pointerup", function (event) {
      if (!swipe || !event.isPrimary || event.pointerType !== "touch") return;
      const dx = event.clientX - swipe.x;
      const dy = event.clientY - swipe.y;
      swipe = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.3) move(dx < 0 ? 1 : -1, true);
    });
    document.addEventListener("visibilitychange", schedule);
    reducedMotion.addEventListener("change", function () {
      if (reducedMotion.matches) setPlaying(false);
    });

    controls.hidden = false;
    setPlaying(playing);
  }

  const gallery = document.querySelector("[data-portal-gallery]");
  if (gallery) initPortalGallery(gallery);

  // 企業データベースの絞り込み（JavaScript が無くても一覧はそのまま出る）
  var cf = document.querySelector("[data-company-filter]");
  if (cf) {
    var cards = Array.prototype.slice.call(cf.querySelectorAll(".company-card[data-text]"));
    var qEl = cf.querySelector("[data-cf-q]");
    var resEl = cf.querySelector("[data-cf-result]");
    var btns = Array.prototype.slice.call(cf.querySelectorAll("[data-cf-cat]"));
    var cat = "";
    var apply = function () {
      var q = (qEl && qEl.value || "").trim().toLowerCase();
      var hit = 0;
      cards.forEach(function (el) {
        var okCat = !cat || (" " + el.getAttribute("data-cat") + " ").indexOf(" " + cat + " ") !== -1;
        var okText = !q || (el.getAttribute("data-text") || "").indexOf(q) !== -1;
        el.hidden = !(okCat && okText);
        if (!el.hidden) hit++;
      });
      if (!resEl) return;
      if (!q && !cat) { resEl.hidden = true; return; }
      resEl.hidden = false;
      resEl.textContent = hit ? resEl.getAttribute("data-hit").replace("{n}", hit) : resEl.getAttribute("data-none");
    };
    if (qEl) qEl.addEventListener("input", apply);
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        cat = b.getAttribute("data-cf-cat") || "";
        btns.forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        apply();
      });
    });
  }

  // 残り時間。JavaScript が動かないときは、生成時の「あと○日」がそのまま出る（カードの小さい表示は出ない）。
  //   data-fmt="long"  … 打ち上げまで あと40日18時間
  //   data-fmt="short" … あと40日 18時間 03分（1日を切ったら あと 05:12:33）
  var els = Array.prototype.slice.call(document.querySelectorAll("[data-start]"));
  if (!els.length) return;
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function tick() {
    var now = Date.now();
    els.forEach(function (el) {
      var t = Date.parse(el.getAttribute("data-start"));
      if (isNaN(t)) return;
      var s = Math.floor((t - now) / 1000);
      var fmt = el.getAttribute("data-fmt") || "long";
      if (s <= 0) {
        // 予定時刻を過ぎた直後の6時間だけ「まもなく」。それ以降はデータの更新待ちなので何も出さない。
        el.textContent = -s <= 6 * 3600 ? (fmt === "long" ? "打ち上げ予定の時刻になりました" : "まもなく") : "";
        return;
      }
      var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), sec = s % 60;
      if (fmt === "long") {
        el.textContent = "打ち上げまで あと" + (d ? d + "日" : "") + h + "時間" + (d ? "" : m + "分");
      } else {
        el.textContent = d ? "あと" + d + "日 " + h + "時間 " + pad(m) + "分" : "あと " + pad(h) + ":" + pad(m) + ":" + pad(sec);
      }
    });
  }
  tick();
  setInterval(tick, 1000);
})();
