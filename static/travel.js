(() => {
  'use strict';
  const chart = document.querySelector('[data-visit-chart]');
  if (chart) {
    const $ = key => chart.querySelector(key);
    const plot = $('.travel-plot');
    const from = $('[data-arrive]'), to = $('[data-leave]');
    const result = $('[data-date-result]'), empty = result.textContent;
    const day = iso => Date.parse(iso + 'T00:00:00Z') / 86400000;
    const axis = day(plot.dataset.from), size = day(plot.dataset.to) - axis + 1;
    const inView = pct => Math.max(0, Math.min(pct, 100));
    const compare = () => {
      const a = from.value, b = to.value || a;
      const invalid = !!a && day(b) < day(a);
      const valid = !!a && !invalid && from.validity.valid && to.validity.valid;
      to.setAttribute('aria-invalid', String(invalid));
      const plans = [], reserves = [];
      for (const row of chart.querySelectorAll('.board-flight')) {
        const {name, day: date, first, last} = row.dataset;
        const plan = valid && day(a) <= day(date) && day(b) >= day(date);
        const reserve = valid && !plan && day(b) >= day(first) && day(a) <= day(last);
        if (plan) plans.push(name);
        if (reserve) reserves.push(name);
        const label = row.querySelector('[data-travel-overlap]');
        label.hidden = !valid;
        label.textContent = plan ? '予定日を含む' : reserve ? '予備期間のみ' : '重なりなし';
        row.classList.toggle('has-plan', plan);
        row.classList.toggle('has-backup', reserve);
        const range = row.querySelector('.board-range');
        range.hidden = !valid || day(a) >= axis + size || day(b) < axis;
        if (!range.hidden) {
          range.style.left = inView((day(a) - axis) / size * 100) + '%';
          range.style.right = (100 - inView((day(b) + 1 - axis) / size * 100)) + '%';
        }
      }
      $('[data-key-range]').hidden = !valid;
      let text = empty;
      if (invalid) text = '最終日は初日と同じ日か、それより後の日にしてください。';
      else if (!valid && (a || to.value)) text = '旅行の初日と、最終日の日付を確認してください。';
      else if (valid) {
        text = plans.length ? '予定日が重なるのは' + plans.join('、') + 'です。' : '掲載中の打ち上げ予定日とは重なりません。';
        if (reserves.length) text += reserves.join('、') + 'は予備期間だけが重なります。';
      }
      result.textContent = text;
    };
    chart.addEventListener('input', compare);
    chart.addEventListener('change', compare);
    $('[data-visit-clear]').addEventListener('click', () => {
      from.value = to.value = '';
      compare();
      from.focus();
    });
    $('.visit-query').hidden = false;
    compare();
  }

  const box = document.querySelector('[data-budget]');
  if (!box) return;
  const $ = key => box.querySelector(key);
  const form = $('.plan-input');
  if (!form) return;
  const rows = Array.from(box.querySelectorAll('[data-fare]'));
  const fields = Array.from(form.querySelectorAll('input'));
  const party = $('[data-party]'), total = $('[data-total]');
  const details = $('[data-trip-details]'), fallback = $('textarea');
  const status = $('[data-copy-status]');
  const price = n => n.toLocaleString('ja-JP') + '円';
  const decode = (el, i) => {
    const value = el.value.trim().normalize('NFKC');
    const valid = i < 2 ? /^\d{1,2}$/.test(value) :
      /^(?:\d{0,8}|\d{1,3}(?:,\d{3}){1,2})$/.test(value) && value.replace(/,/g, '').length <= 8;
    el.setAttribute('aria-invalid', String(!valid));
    return valid ? Number(value.replace(/,/g, '')) : NaN;
  };
  let printable = '';
  const show = () => {
    printable = '';
    status.textContent = '';
    fallback.hidden = true;
    const flight = $('[data-trip-flight]').selectedOptions[0];
    const rule = $('[data-trip-fare]').selectedOptions[0];
    const info = flight.dataset;
    $('[data-trip-when]').textContent = info.time;
    const [adults, children, room, ride, extra] = fields.map(decode);
    const ok = Number.isFinite(adults + children) && adults + children > 0;
    party.textContent = ok ? '大人' + adults + '人\n子ども' + children + '人' : '合計';
    const fares = rows.map(row => {
      const cost = adults * Number(row.dataset.adult) + children * Number(row.dataset.child);
      row.querySelector('[data-cost]').textContent = ok ? price(cost) : '—';
      row.classList.toggle('selected-fare', rows[Number(rule.value)] === row);
      return cost;
    });
    details.hidden = true;
    if (!ok) {
      total.textContent = '人数はそれぞれ0〜99人の整数で、合計1人以上にしてください。';
      return;
    }
    if (!Number.isFinite(room + ride + extra)) {
      total.textContent = '金額は0〜99,999,999円の整数で入力してください。空欄は0円です。';
      return;
    }
    if (Date.now() > Date.parse(info.end)) {
      total.textContent = 'この予定時間帯は過ぎました。公式発表で実施・延期の結果を確認してください。';
      return;
    }
    const notes = [];
    const flightNote = document.getElementById('visit-' + flight.value);
    if (flightNote) {
      flightNote.querySelectorAll('.visit-due').forEach(line => {
        if (line.hasAttribute('data-operator')) return;
        const past = Date.now() >= Date.parse(line.dataset.visitUntil);
        const kind = line.querySelector('a').textContent.replace(' ↗', '');
        notes.push(kind + 'は' + line.querySelector('time').textContent +
          (past ? 'で期限経過。' : 'が期限。'));
      });
    }
    if (form.dataset.site === 'tanegashima') {
      if (flight.value === 'h3-f11') notes.push('予定開始は朝8時。前日までの入島を検討。1月10日はプリンセスわかさが運休予定。');
      if (flight.value === 'h3-f12') notes.push('予定時間帯の終了は17:30、鹿児島行き最終高速船は16:40発。宿泊と翌日の移動を確認。');
      if (adults + children > 8) notes.push('コスモテック展望公園は1組8人・車1台まで。');
      if (rule.value === '1') notes.push('高速船代は片道分のみ。復路の費用は別途確認。');
      if (rule.value === '0') notes.push('往復割引の有効期間は7日間。');
    }
    if (form.dataset.site === 'uchinoura') {
      notes.push(rule.value === '0' ? '肝付町文化センターへ6:45〜8:00に入庫。8時を過ぎると乗車不可。' :
        '鹿児島中央駅西口バスロータリーに8時集合。');
      notes.push('昼食を持参。集合は変更の場合あり。帰着は打ち上げ時刻に合わせて遅れることがあります。');
    }
    if (form.dataset.site === 'kii') {
      notes.push('当日券なし。一般用の駐車場はありません。駅の送迎・臨時駐車場はプランを確認。');
      if (Number(rule.value) < 2) {
        if (rule.value === '1') notes.push('特別見学席は那智勝浦会場のみ。');
        notes.push('1/16以降の延期発表なら1/22の入場券の払い戻しなし。再購入の入場券は別に' + price(fares[2]) + '。');
      } else {
        notes.push('延期後の開催・日時を確認。この計算は買い直す入場券代だけを含みます。1/22の入場券代は除きます。');
      }
    }
    const cost = fares[Number(rule.value)];
    const sum = cost + room + ride;
    const postponed = form.dataset.site === 'kii' && Number(rule.value) >= 2;
    const date = (postponed ? '当初の予定　' : '') + info.long;
    const entries = [
      date, '予備期間　' + info.backup,
      '大人' + adults + '人、子ども' + children + '人',
      rows[Number(rule.value)].querySelector('th').textContent + '　' + price(cost),
      '宿泊費 ' + (fields[2].value.trim() ? price(room) : '未入力') +
        ' ／ ほかの交通費など ' + (fields[3].value.trim() ? price(ride) : '未入力')
    ];
    const delayed = fields[4].value.trim() ? '追加費用 ' + price(extra) + ' を含めると ' + price(sum + extra) : '';
    const figure = document.createElement('strong');
    figure.textContent = price(sum);
    total.replaceChildren('入力分の合計', figure);
    $('[data-itinerary]').textContent = entries.join('\n');
    $('[data-delay-total]').textContent = delayed;
    $('[data-delay-total]').hidden = !delayed;
    const tips = [info.entry, ...notes];
    $('[data-reminders]').replaceChildren(...tips.map(text => {
      const li = document.createElement('li'); li.textContent = text; return li;
    }));
    printable = [
      'UCHU　打ち上げ見学のメモ', ...entries, '入力分の合計　' + price(sum), delayed,
      '出発前の確認', ...tips, '予定変更・残席・条件は公式ページで確認してください。',
      info.link, $('a').href, location.origin + location.pathname
    ].filter(Boolean).join('\n');
    details.hidden = false;
  };
  for (const event of ['input', 'change']) form.addEventListener(event, show);
  $('[data-copy-trip]').addEventListener('click', async () => {
    show();
    if (!printable) return;
    try {
      await navigator.clipboard.writeText(printable);
      status.textContent = '予定と費用をコピーしました。';
    } catch (_) {
      fallback.hidden = false; fallback.value = printable; fallback.select();
      status.textContent = '選択したメモをコピーしてください。';
    }
  });
  $('[data-print-trip]').addEventListener('click', () => {
    show();
    if (!printable) return;
    document.body.classList.add('printing-itinerary');
    window.print();
  });
  window.addEventListener('afterprint', () => document.body.classList.remove('printing-itinerary'));
  function followFlight() {
    const selected = location.hash.replace('#visit-', '');
    const select = $('[data-trip-flight]');
    if (location.hash.startsWith('#visit-') && Array.from(select.options).some(o => o.value === selected)) {
      select.value = selected;
    }
    show();
  }
  window.addEventListener('hashchange', followFlight);
  window.addEventListener('pageshow', show);
  followFlight();
  form.hidden = false;
})();
