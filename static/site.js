/* UCHU — メニューの開閉と、打ち上げまでの残り時間（依存なし） */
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
