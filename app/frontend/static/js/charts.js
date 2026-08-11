/* نمودارهای SVG بدون هیچ کتابخانه بیرونی. هر نمودار از داده واقعی ذخیره‌شده
   ساخته می‌شود؛ نبود داده صراحتاً با پیام «داده کافی نیست» نشان داده می‌شود. */
(function (global) {
  'use strict';

  const PALETTE = ['#6d8cff', '#8b6dff', '#31d0a5', '#f5b544', '#4cc4f0',
                   '#f4676b', '#c084fc', '#34d399'];
  const esc = (t) => Fmt.esc(t);

  function noData(message) {
    return `<div class="empty" style="padding:32px"><div class="empty-icon">◔</div>
      <p>${esc(message || 'داده کافی برای رسم این نمودار وجود ندارد.')}</p></div>`;
  }

  function niceMax(value) {
    if (!value || value <= 0) return 1;
    const magnitude = Math.pow(10, Math.floor(Math.log10(value)));
    const scaled = value / magnitude;
    const step = scaled <= 1 ? 1 : scaled <= 2 ? 2 : scaled <= 5 ? 5 : 10;
    return step * magnitude;
  }

  /** نمودار میله‌ای افقی: [{label, value, color?}] */
  function barChart(items, options) {
    const opts = options || {};
    const valid = (items || []).filter((d) => typeof d.value === 'number' && isFinite(d.value));
    if (!valid.length) return noData(opts.emptyMessage);
    const max = Math.max(...valid.map((d) => Math.abs(d.value))) || 1;
    const fmt = opts.format || Fmt.compact;
    return `<div class="bars">${valid.map((d, i) => {
      const pct = Math.max((Math.abs(d.value) / max) * 100, 1.5);
      const color = d.color || PALETTE[i % PALETTE.length];
      return `<div class="bar-row" title="${esc(d.label)}: ${esc(fmt(d.value))}">
        <div class="bar-name">${esc(d.label)}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%;
          background:linear-gradient(90deg,${color},${color}bb)"></div></div>
        <div class="bar-value">${esc(fmt(d.value))}</div>
      </div>`;
    }).join('')}</div>`;
  }

  /** ستون‌های عمودی گروهی: series = [{name,color,values:[]}], labels = [] */
  function groupedColumns(labels, series, options) {
    const opts = options || {};
    const usable = (series || []).filter((s) => s.values.some((v) => typeof v === 'number'));
    if (!labels.length || !usable.length) return noData(opts.emptyMessage);

    const W = 720, H = 260, padL = 54, padR = 14, padT = 16, padB = 42;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const allValues = usable.flatMap((s) => s.values.filter((v) => typeof v === 'number'));
    const max = niceMax(Math.max(...allValues, 0)) || 1;
    const fmt = opts.format || Fmt.compact;

    const groupW = plotW / labels.length;
    const barW = Math.min(groupW / (usable.length + 0.6), 46);
    const gridLines = [0, 0.25, 0.5, 0.75, 1].map((t) => {
      const y = padT + plotH - t * plotH;
      return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}"
        stroke="rgba(255,255,255,.07)" stroke-width="1"/>
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10"
        fill="#6c7791">${esc(fmt(max * t))}</text>`;
    }).join('');

    const bars = labels.map((label, gi) => {
      const groupX = padL + gi * groupW;
      const inner = usable.map((s, si) => {
        const v = s.values[gi];
        if (typeof v !== 'number') return '';
        const h = Math.max((v / max) * plotH, 1);
        const x = groupX + (groupW - barW * usable.length) / 2 + si * barW;
        const y = padT + plotH - h;
        const color = s.color || PALETTE[si % PALETTE.length];
        return `<rect x="${x}" y="${y}" width="${barW - 3}" height="${h}" rx="3"
          fill="${color}" opacity=".9"><title>${esc(s.name)} · ${esc(label)}: ${esc(fmt(v))}</title></rect>`;
      }).join('');
      const short = label.length > 12 ? label.slice(0, 11) + '…' : label;
      return inner + `<text x="${groupX + groupW / 2}" y="${H - padB + 17}" text-anchor="middle"
        font-size="10.5" fill="#a2acc0">${esc(short)}<title>${esc(label)}</title></text>`;
    }).join('');

    const legend = usable.map((s, i) =>
      `<span><span class="legend-swatch" style="background:${s.color || PALETTE[i % PALETTE.length]}"></span>${esc(s.name)}</span>`
    ).join('');

    return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
      ${gridLines}
      <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}"
        stroke="rgba(255,255,255,.14)"/>
      ${bars}
    </svg>${usable.length > 1 ? `<div class="chart-legend">${legend}</div>` : ''}`;
  }

  /** نمودار پراکندگی بازدید در طول زمان: points = [{x: epochMs, y: views, label}] */
  function scatterChart(points, options) {
    const opts = options || {};
    const valid = (points || []).filter(
      (p) => typeof p.x === 'number' && typeof p.y === 'number' && isFinite(p.y));
    if (valid.length < 2) return noData(opts.emptyMessage || 'حداقل ۲ ویدیوی تاریخ‌دار با آمار بازدید لازم است.');

    const W = 720, H = 250, padL = 56, padR = 16, padT = 16, padB = 34;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const xs = valid.map((p) => p.x), ys = valid.map((p) => p.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs) || minX + 1;
    const maxY = niceMax(Math.max(...ys)) || 1;
    const spanX = (maxX - minX) || 1;
    const sx = (x) => padL + ((x - minX) / spanX) * plotW;
    const sy = (y) => padT + plotH - (y / maxY) * plotH;

    const grid = [0, 0.5, 1].map((t) => {
      const y = padT + plotH - t * plotH;
      return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}"
        stroke="rgba(255,255,255,.07)"/>
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10"
        fill="#6c7791">${esc(Fmt.compact(maxY * t))}</text>`;
    }).join('');

    const dots = valid.map((p) => {
      const color = p.color || PALETTE[0];
      return `<circle cx="${sx(p.x).toFixed(1)}" cy="${sy(p.y).toFixed(1)}" r="4.5"
        fill="${color}" opacity=".78" stroke="${color}" stroke-width="1">
        <title>${esc(p.label || '')}\n${esc(Fmt.num(p.y))} بازدید · ${esc(new Date(p.x).toLocaleDateString(Fmt.LOCALE))}</title>
      </circle>`;
    }).join('');

    // خط روند کمترین مربعات روی نقاط رسم‌شده.
    let trend = '';
    const n = valid.length;
    const meanX = xs.reduce((a, b) => a + b, 0) / n;
    const meanY = ys.reduce((a, b) => a + b, 0) / n;
    let numTerm = 0, denTerm = 0;
    valid.forEach((p) => { numTerm += (p.x - meanX) * (p.y - meanY); denTerm += (p.x - meanX) ** 2; });
    if (denTerm > 0) {
      const slope = numTerm / denTerm;
      const y1 = meanY + slope * (minX - meanX);
      const y2 = meanY + slope * (maxX - meanX);
      const clamp = (v) => Math.max(0, Math.min(maxY, v));
      trend = `<line x1="${sx(minX)}" y1="${sy(clamp(y1))}" x2="${sx(maxX)}" y2="${sy(clamp(y2))}"
        stroke="#8b6dff" stroke-width="1.5" stroke-dasharray="5 4" opacity=".65"/>`;
    }

    const dateLabel = (t) => new Date(t).toLocaleDateString(Fmt.LOCALE, { month: 'short', year: '2-digit' });
    return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
      ${grid}
      <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}"
        stroke="rgba(255,255,255,.14)"/>
      ${trend}${dots}
      <text x="${padL}" y="${H - 10}" font-size="10" fill="#6c7791">${esc(dateLabel(minX))}</text>
      <text x="${W - padR}" y="${H - 10}" text-anchor="end" font-size="10"
        fill="#6c7791">${esc(dateLabel(maxX))}</text>
    </svg>
    <div class="chart-legend"><span><span class="legend-swatch" style="background:#8b6dff"></span>
      خط روند (کمترین مربعات) روی ویدیوهای رسم‌شده</span></div>`;
  }

  /** هیستوگرام توزیع تعداد بازدید. */
  function histogram(values, options) {
    const opts = options || {};
    const valid = (values || []).filter((v) => typeof v === 'number' && isFinite(v));
    if (valid.length < 3) return noData(opts.emptyMessage || 'حداقل ۳ ویدیو با آمار بازدید لازم است.');

    const buckets = Math.min(8, Math.max(4, Math.ceil(Math.sqrt(valid.length))));
    const min = Math.min(...valid), max = Math.max(...valid);
    const width = (max - min) / buckets || 1;
    const counts = new Array(buckets).fill(0);
    valid.forEach((v) => {
      const idx = Math.min(buckets - 1, Math.floor((v - min) / width));
      counts[idx] += 1;
    });
    const labels = counts.map((_, i) => `${Fmt.compact(min + i * width)}`);
    return groupedColumns(labels, [{ name: 'ویدیوها', color: PALETTE[0], values: counts }],
      { format: (v) => Fmt.faDigits(v) });
  }

  /** میله انباشته شورتز در برابر ویدیوی بلند برای هر رقیب. */
  function stackedRatio(items, options) {
    const valid = (items || []).filter((d) => typeof d.shorts === 'number' && typeof d.long === 'number'
      && (d.shorts + d.long) > 0);
    if (!valid.length) return noData((options || {}).emptyMessage);
    return `<div class="bars">${valid.map((d) => {
      const total = d.shorts + d.long;
      const sPct = (d.shorts / total) * 100;
      return `<div class="bar-row">
        <div class="bar-name">${esc(d.label)}</div>
        <div class="bar-track" style="display:flex">
          <div style="width:${sPct}%;background:linear-gradient(90deg,#f5b544,#f5b544bb)"
            title="شورتز: ${Fmt.faDigits(d.shorts)}"></div>
          <div style="width:${100 - sPct}%;background:linear-gradient(90deg,#6d8cff,#6d8cffbb)"
            title="ویدیوی بلند: ${Fmt.faDigits(d.long)}"></div>
        </div>
        <div class="bar-value">${Fmt.faDigits(sPct.toFixed(0))}٪ / ${Fmt.faDigits((100 - sPct).toFixed(0))}٪</div>
      </div>`;
    }).join('')}</div>
    <div class="chart-legend">
      <span><span class="legend-swatch" style="background:#f5b544"></span>شورتز</span>
      <span><span class="legend-swatch" style="background:#6d8cff"></span>ویدیوی بلند</span>
    </div>`;
  }

  global.Charts = { PALETTE, barChart, groupedColumns, scatterChart, histogram, stackedRatio, noData };
})(window);
