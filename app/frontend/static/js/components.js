/* اجزای قابل استفاده مجدد رابط: کارت آمار، جدول، پنجره، اعلان و خطا. */
(function (global) {
  'use strict';

  const esc = (t) => Fmt.esc(t);

  /* ------------------------------------------------------------------ */
  /* برچسب کیفیت داده                                                    */
  /* ------------------------------------------------------------------ */
  const QUALITY_TITLE = {
    collected: 'مستقیماً از یوتیوب و با yt-dlp دریافت شده',
    calculated: 'توسط این برنامه از داده‌های دریافتی محاسبه شده',
    estimated: 'برآورد بر پایه تنظیمات شما — داده یوتیوب نیست',
    unavailable: 'یوتیوب این مقدار را برای این مورد ارائه نمی‌دهد'
  };

  const QUALITY_LABEL = {
    collected: 'دریافتی',
    calculated: 'محاسبه‌شده',
    estimated: 'تخمینی',
    unavailable: 'نامشخص'
  };

  function qualityPill(quality) {
    if (!quality) return '';
    const label = QUALITY_LABEL[quality] || quality;
    return `<span class="q-pill q-${quality}" title="${esc(QUALITY_TITLE[quality] || '')}">${esc(label)}</span>`;
  }

  /** کارت آمار از روی دیکشنری Metric با کلیدهای {label, value, quality, unit, note}. */
  function statCard(metricObj, opts) {
    const o = opts || {};
    if (!metricObj) return '';
    const q = metricObj.quality || 'unavailable';
    const missing = q === 'unavailable' || Fmt.isMissing(metricObj.value);
    const display = missing ? Fmt.NA
      : (o.format ? o.format(metricObj.value) : Fmt.metric(metricObj.key || '', metricObj.value, o.currency));
    return `<div class="stat" ${metricObj.note ? `title="${esc(metricObj.note)}"` : ''}>
      <div class="stat-label">${esc(metricObj.label)} ${qualityPill(q)}</div>
      <div class="stat-value ${missing ? 'na' : ''}">${esc(display)}</div>
      ${metricObj.note ? `<div class="stat-foot">${esc(Fmt.truncate(metricObj.note, 78))}</div>` : ''}
    </div>`;
  }

  function statCards(metrics, keys, opts) {
    return keys.map((k) => statCard(metrics[k], opts)).filter(Boolean).join('');
  }

  /* ------------------------------------------------------------------ */
  /* خطاها                                                                */
  /* ------------------------------------------------------------------ */
  function errorPanel(err, opts) {
    const o = opts || {};
    const e = err || {};
    return `<div class="alert alert-error">
      <div class="alert-icon">⚠</div>
      <div style="flex:1">
        <div class="alert-title">${esc(e.message || 'مشکلی پیش آمد.')}</div>
        ${e.hint ? `<div class="alert-body">${esc(e.hint)}</div>` : ''}
        ${e.technical ? `<details class="tech">
          <summary>جزئیات فنی</summary>
          <pre>${esc(e.technical)}</pre>
        </details>` : ''}
        ${o.retryLabel ? `<div style="margin-top:12px">
          <button class="btn btn-sm" data-action="${esc(o.retryAction || 'retry')}">${esc(o.retryLabel)}</button>
        </div>` : ''}
      </div>
    </div>`;
  }

  function emptyState(icon, title, message, actionHtml) {
    return `<div class="empty">
      <div class="empty-icon">${icon}</div>
      <h3>${esc(title)}</h3>
      <p>${esc(message)}</p>
      ${actionHtml || ''}
    </div>`;
  }

  function loading(label) {
    return `<div class="empty"><div class="spinner" style="margin-bottom:14px"></div>
      <p>${esc(label || 'در حال بارگذاری…')}</p></div>`;
  }

  /* ------------------------------------------------------------------ */
  /* تصویر پروفایل و بندانگشتی                                            */
  /* ------------------------------------------------------------------ */
  function avatar(url, name, cls) {
    const initials = (name || '?').replace(/^@/, '').slice(0, 2).toUpperCase();
    if (url) {
      return `<img class="avatar ${cls || ''}" src="${esc(url)}" alt="" loading="lazy"
        referrerpolicy="no-referrer"
        onerror="this.outerHTML='<div class=&quot;avatar avatar-fallback ${cls || ''}&quot;>${esc(initials)}</div>'">`;
    }
    return `<div class="avatar avatar-fallback ${cls || ''}">${esc(initials)}</div>`;
  }

  function thumbnail(url, videoId, cls) {
    const src = url || (videoId ? `https://i.ytimg.com/vi/${videoId}/hqdefault.jpg` : '');
    if (!src) return `<div class="thumb ${cls || ''}"></div>`;
    return `<img class="thumb ${cls || ''}" src="${esc(src)}" alt="" loading="lazy"
      referrerpolicy="no-referrer" onerror="this.style.visibility='hidden'">`;
  }

  /* ------------------------------------------------------------------ */
  /* جدول ویدیوها با مرتب‌سازی و صفحه‌بندی                                 */
  /* ------------------------------------------------------------------ */
  const VIDEO_COLUMNS = [
    { key: 'thumbnail', label: '', sortable: false, width: '116px' },
    { key: 'title', label: 'عنوان', sortable: true, type: 'text' },
    { key: 'upload_date', label: 'تاریخ', sortable: true, type: 'date', num: true },
    { key: 'view_count', label: 'بازدید', sortable: true, num: true },
    { key: 'like_count', label: 'پسند', sortable: true, num: true },
    { key: 'comment_count', label: 'دیدگاه', sortable: true, num: true },
    { key: 'duration', label: 'مدت', sortable: true, num: true },
    { key: 'views_per_day', label: 'بازدید روزانه', sortable: true, num: true }
  ];

  function sortVideos(videos, key, dir) {
    const factor = dir === 'asc' ? 1 : -1;
    return [...videos].sort((a, b) => {
      let av = a[key], bv = b[key];
      if (key === 'upload_date') { av = a.timestamp || 0; bv = b.timestamp || 0; }
      if (key === 'title') {
        return factor * String(av || '').localeCompare(String(bv || ''));
      }
      const aMissing = Fmt.isMissing(av), bMissing = Fmt.isMissing(bv);
      if (aMissing && bMissing) return 0;
      if (aMissing) return 1;          // مقادیر نامشخص همیشه به انتها می‌روند
      if (bMissing) return -1;
      return factor * (bv - av) * -1 * -1;
    });
  }

  function videoTable(videos, state, opts) {
    const o = opts || {};
    const s = state;
    const cols = VIDEO_COLUMNS;
    const head = cols.map((c) => {
      const sorted = s.sortKey === c.key;
      const arrow = sorted ? (s.sortDir === 'asc' ? '▲' : '▼') : '⇅';
      return `<th class="${c.num ? 'num' : ''} ${c.sortable ? 'sortable' : ''} ${sorted ? 'sorted' : ''}"
        ${c.width ? `style="width:${c.width}"` : ''}
        ${c.sortable ? `data-sort="${c.key}"` : ''}>${esc(c.label)}
        ${c.sortable ? `<span class="sort-arrow">${arrow}</span>` : ''}</th>`;
    }).join('');

    if (!videos.length) {
      return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead></table></div>
        ${emptyState('▤', 'ویدیویی مطابقت ندارد', 'جست‌وجو یا فیلتر را پاک کنید.')}`;
    }

    const rows = videos.map((v) => {
      const patterns = (v.title_analysis_short || []).slice(0, 3);
      return `<tr data-video="${esc(v.video_id)}">
        <td>${thumbnail(v.thumbnail_url, v.video_id, 'thumb-sm')}</td>
        <td class="title-cell">
          <span class="title-link" data-video-open="${esc(v.video_id)}">${esc(v.title || 'بدون عنوان')}</span>
          <div class="title-meta">
            ${v.is_short ? '<span class="badge badge-warn" style="padding:1px 7px;font-size:10px">شورتز</span>' : ''}
            ${v.live_status === 'was_live' ? '<span class="badge" style="padding:1px 7px;font-size:10px">پخش زنده بوده</span>' : ''}
            ${v.detail_level === 'flat' ? '<span class="dim" title="اطلاعات کامل این ویدیو دریافت نشد">داده ناقص</span>' : ''}
            ${patterns.map((p) => `<span class="dim">${esc(p)}</span>`).join('')}
          </div>
        </td>
        <td class="num nowrap">${esc(Fmt.date(v.upload_date))}
          <div class="title-meta" style="justify-content:flex-end">${esc(Fmt.relative(v.upload_date))}</div></td>
        <td class="num ${Fmt.isMissing(v.view_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.view_count))}</td>
        <td class="num ${Fmt.isMissing(v.like_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.like_count))}</td>
        <td class="num ${Fmt.isMissing(v.comment_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.comment_count))}</td>
        <td class="num ${Fmt.isMissing(v.duration) ? 'cell-na' : ''}">${esc(Fmt.duration(v.duration))}</td>
        <td class="num ${Fmt.isMissing(v.views_per_day) ? 'cell-na' : ''}">${esc(Fmt.compact(v.views_per_day))}</td>
      </tr>`;
    }).join('');

    return `<div class="table-wrap"><table>
      <thead><tr>${head}</tr></thead><tbody>${rows}</tbody>
    </table></div>`;
  }

  function pagination(total, page, pageSize) {
    const pages = Math.max(1, Math.ceil(total / pageSize));
    const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
    const to = Math.min(page * pageSize, total);
    return `<div class="pagination">
      <span>نمایش ${Fmt.faDigits(from)}–${Fmt.faDigits(to)} از ${Fmt.faDigits(total)}</span>
      <div class="page-btns">
        <button class="btn btn-sm" data-page="prev" ${page <= 1 ? 'disabled' : ''}>قبلی</button>
        <span style="padding:6px 10px">صفحه ${Fmt.faDigits(page)} از ${Fmt.faDigits(pages)}</span>
        <button class="btn btn-sm" data-page="next" ${page >= pages ? 'disabled' : ''}>بعدی</button>
      </div>
    </div>`;
  }

  /* ------------------------------------------------------------------ */
  /* پنجره گفت‌وگو و اعلان                                                */
  /* ------------------------------------------------------------------ */
  const backdrop = () => document.getElementById('modalBackdrop');

  function openModal(config) {
    const bd = backdrop();
    document.getElementById('modalTitle').textContent = config.title || '';
    document.getElementById('modalBody').innerHTML = config.body || '';
    const foot = document.getElementById('modalFoot');
    foot.innerHTML = (config.buttons || []).map((b, i) =>
      `<button class="btn ${b.class || ''}" data-modal-btn="${i}">${esc(b.label)}</button>`).join('');
    foot.querySelectorAll('[data-modal-btn]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const spec = config.buttons[Number(btn.dataset.modalBtn)];
        const result = spec.onClick ? spec.onClick() : undefined;
        if (result !== false) closeModal();
      });
    });
    bd.hidden = false;
    const focusTarget = document.querySelector('#modalBody input, #modalBody select');
    if (focusTarget) setTimeout(() => { focusTarget.focus(); focusTarget.select?.(); }, 40);
  }

  function closeModal() { backdrop().hidden = true; }

  function confirmModal(title, message, onConfirm, confirmLabel) {
    openModal({
      title,
      body: `<p>${esc(message)}</p>`,
      buttons: [
        { label: 'انصراف', class: 'btn-ghost' },
        { label: confirmLabel || 'تأیید', class: 'btn-danger', onClick: onConfirm }
      ]
    });
  }

  function toast(type, title, message, timeout) {
    const stack = document.getElementById('toastStack');
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.innerHTML = `<div style="flex:1">
      <div class="toast-title">${esc(title)}</div>
      ${message ? `<div class="toast-msg">${esc(message)}</div>` : ''}</div>`;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.transition = 'opacity .25s, transform .25s';
      el.style.opacity = '0';
      el.style.transform = 'translateX(-18px)';
      setTimeout(() => el.remove(), 260);
    }, timeout || 3800);
  }

  global.UI = {
    qualityPill, statCard, statCards, errorPanel, emptyState, loading,
    avatar, thumbnail, videoTable, sortVideos, pagination,
    openModal, closeModal, confirmModal, toast, VIDEO_COLUMNS
  };
})(window);
