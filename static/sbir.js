// 表と履歴に同じ公表日の境界を適用する。金額は集計済みの百万円単位。
(() => {
  const root = document.querySelector('.sbir');
  if (!root) return;
  const $ = selector => root.querySelector(selector);
  const picker = $('#gate-date');
  const latest = picker.options.length - 1;
  const projects = [...root.querySelectorAll('[data-code]')];
  let exportRows = [];
  let copySeq = 0;
  const shown = n => n == null ? '—' : (n / 100).toString();
  function refresh() {
    copySeq++;
    $('[data-feedback]').textContent = '';
    const opt = picker.selectedOptions[0];
    const at = opt.value;
    $('#as-of').dateTime = at;
    $('#as-of').textContent = $('[data-cutoff]').textContent = at.replaceAll('-', '/');
    $('#sbir-action').textContent = opt.dataset.label;
    $('#sbir-source').href = opt.dataset.pdf;
    $('[data-move="-1"]').disabled = picker.selectedIndex === 0;
    $('[data-move="1"]').disabled = $('[data-today]').disabled = picker.selectedIndex === latest;

    exportRows = projects.map(project => {
      const cells = [null, null, null];
      const {code, name, field} = project.dataset;
      let last;
      for (const event of project.querySelectorAll('[data-event]')) {
        event.hidden = event.dataset.event > at;
        if (!event.hidden) {
          cells[Number(event.dataset.phase) - 1] = Number(event.dataset.current);
          last = event;
        }
      }
      const bar = $('[data-compare="' + code + '"]');
      const delta = bar.querySelector('.sbir-delta');
      const change = last.dataset.change;
      delta.hidden = last.dataset.event !== at;
      delta.textContent = delta.hidden ? '' : picker.selectedIndex === 0 ? '採択時' :
        change === '' ? '上限据え置き' : '今回 ' + (Number(change) > 0 ? '＋' : '') + shown(Number(change)) + '億円';
      bar.querySelector('.sbir-number').firstChild.nodeValue = shown(Number(last.dataset.total));
      bar.querySelectorAll('.sbir-track i').forEach((node, i) => {
        node.style.width = (100 * (cells[i] || 0) / root.dataset.ceiling).toFixed(3) + '%';
      });
      bar.querySelectorAll('.sbir-breakdown b').forEach((node, i) => node.textContent = shown(cells[i]));
      const permalink = new URL(location.pathname, location.origin);
      permalink.searchParams.set('at', at);
      permalink.hash = code;
      return [at, field, name, ...cells, last.dataset.total, last.dataset.event,
              last.querySelector('.sbir-note span').textContent, last.querySelector('a').href,
              root.dataset.checked, permalink.href];
    });
  }
  function fromUrl() {
    picker.value = new URL(location.href).searchParams.get('at') || '';
    if (picker.selectedIndex < 0) picker.selectedIndex = latest;
    refresh();
  }
  function permalink() {
    const link = new URL(location.href);
    link.searchParams.set('at', picker.value);
    link.hash = 'compare';
    return link;
  }
  function change(index) {
    if (index < 0 || index > latest) return;
    picker.selectedIndex = index;
    refresh();
    const url = new URL(location.href);
    url.searchParams.set('at', picker.value);
    url.hash = '';
    history.replaceState(history.state, '', url);
  }
  picker.addEventListener('change', () => change(picker.selectedIndex));
  root.querySelectorAll('[data-move]').forEach(button => {
    button.addEventListener('click', () => change(picker.selectedIndex + Number(button.dataset.move)));
  });
  $('[data-today]').addEventListener('click', () => change(latest));
  $('[data-save]').addEventListener('click', () => {
    const quote = value => '"' + String(value ?? '').replaceAll('"', '""') + '"';
    const content = [JSON.parse(root.dataset.fields), ...exportRows].map(row => row.map(quote).join(',')).join('\r\n');
    const file = new Blob(['\uFEFF', content, '\r\n'], {type: 'text/csv;charset=utf-8'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(file);
    a.download = 'uchu-sbir-' + picker.value + '.csv';
    root.append(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 15000);
  });
  $('[data-copy]').addEventListener('click', async () => {
    const url = permalink().href;
    const seq = ++copySeq;
    try {
      await navigator.clipboard.writeText(url);
      if (seq === copySeq) $('[data-feedback]').textContent = 'URLをコピーしました。';
    } catch {
      if (seq === copySeq) $('[data-feedback]').textContent = 'このURLを選択してコピーできます。' + url;
    }
  });
  window.addEventListener('popstate', fromUrl);
  fromUrl();
})();
