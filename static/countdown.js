// 打ち上げまでの残り時間。JavaScript が動かないときは、生成時の「あと○日」がそのまま出る。
(function () {
  var els = document.querySelectorAll('.countdown[data-start]');
  if (!els.length) return;
  function tick() {
    var now = Date.now();
    els.forEach(function (el) {
      var t = Date.parse(el.getAttribute('data-start'));
      if (isNaN(t)) return;
      var s = Math.floor((t - now) / 1000);
      if (s <= 0) { el.textContent = '打ち上げ予定の時刻になりました'; return; }
      var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
      el.textContent = '打ち上げまで あと' + (d ? d + '日' : '') + h + '時間' + (d ? '' : m + '分');
    });
  }
  tick();
  setInterval(tick, 30000);
})();
