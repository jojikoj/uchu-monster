/* UCHU — メニュー、トップの写真、打ち上げまでの残り時間（依存なし） */
(function () {
  "use strict";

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
    let swipe, blockClickUntil = 0;
    if (slides.length < 2) return;
    gallery.addEventListener("click", function (e) {
      if (Date.now() < blockClickUntil && e.target.closest("a")) e.preventDefault();
    }, true);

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
      controls.querySelector(".slide-index").textContent = String(current + 1).padStart(2, "0") + " / " + String(slides.length).padStart(2, "0");
      if (manual) {
        status.textContent = (current + 1) + " / " + slides.length + "　" + next.querySelector(".banner-title").textContent;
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
      if (event.isPrimary && event.pointerType === "touch" && !event.target.closest("button")) {
        swipe = { x: event.clientX, y: event.clientY };
      }
    });
    gallery.addEventListener("pointercancel", function () { swipe = null; });
    gallery.addEventListener("pointerup", function (event) {
      if (!swipe || !event.isPrimary || event.pointerType !== "touch") return;
      const dx = event.clientX - swipe.x;
      const dy = event.clientY - swipe.y;
      swipe = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.3) {
        blockClickUntil = Date.now() + 450;
        move(dx < 0 ? 1 : -1, true);
      }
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

  // 残り時間。JavaScript が動かないときは、生成時の「あと○日」がそのまま出る（カードの小さい表示は出ない）。
  //   data-fmt="long"  … 打ち上げまで あと40日18時間
  //   data-fmt="short" … あと40日 18時間 03分（1日を切ったら あと 05:12:33）
  var els = Array.prototype.slice.call(document.querySelectorAll("[data-start]"));
  var deadlines = Array.from(document.querySelectorAll("[data-visit-until]"));
  if (!els.length && !deadlines.length) return;
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function tick() {
    var now = Date.now();
    for (const item of deadlines) {
      if (now >= Date.parse(item.dataset.visitUntil)) {
        item.querySelector("[data-visit-passed]").hidden = false;
        const link = item.querySelector("[data-visit-file]");
        if (link) link.hidden = true;
      }
    }
    els.forEach(function (el) {
      var t = Date.parse(el.getAttribute("data-start"));
      if (isNaN(t)) return;
      var s = Math.ceil((t - now) / 1000);
      var fmt = el.getAttribute("data-fmt") || "long";
      if (s <= 0) {
        const end = Date.parse(el.dataset.end || "");
        el.textContent = Number.isFinite(end) ? (now <= end ? "予定時間帯です" : "時間帯を経過・続報を確認") : "";
        return;
      }
      var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), sec = s % 60;
      if (fmt === "long") {
        el.textContent = (el.dataset.end ? "予定時間帯まで あと" : "打ち上げまで あと") + (d ? d + "日" : "") + h + "時間" + (d ? "" : m + "分");
      } else {
        el.textContent = d ? "あと" + d + "日 " + h + "時間 " + pad(m) + "分" : "あと " + pad(h) + ":" + pad(m) + ":" + pad(sec);
      }
    });
  }
  tick();
  setInterval(tick, 1000);
})();
