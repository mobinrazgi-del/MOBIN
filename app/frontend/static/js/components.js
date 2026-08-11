/* Reusable UI building blocks: stat cards, tables, modals, toasts, errors. */
(function (global) {
  'use strict';

  const esc = (t) => Fmt.esc(t);

  /* ------------------------------------------------------------------ */
  /* Quality pills                                                       */
  /* ------------------------------------------------------------------ */
  const QUALITY_TITLE = {
    collected: 'Collected directly from YouTube via yt-dlp',
    calculated: 'Calculated by this app from collected data',
    estimated: 'Estimated projection based on your settings - not YouTube data',
    unavailable: 'Not available from YouTube for this item'
  };

  function qualityPill(quality) {
    if (!quality) return '';
    const label = quality === 'unavailable' ? 'n/a' : quality;
    return `<span class="q-pill q-${quality}" title="${esc(QUALITY_TITLE[quality] || '')}">${esc(label)}</span>`;
  }

  /**
   * Stat card from a Metric dict {label, value, quality, unit, note}.
   */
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
  /* Errors                                                              */
  /* ------------------------------------------------------------------ */
  function errorPanel(err, opts) {
    const o = opts || {};
    const e = err || {};
    return `<div class="alert alert-error">
      <div class="alert-icon">⚠</div>
      <div style="flex:1">
        <div class="alert-title">${esc(e.message || 'Something went wrong.')}</div>
        ${e.hint ? `<div class="alert-body">${esc(e.hint)}</div>` : ''}
        ${e.technical ? `<details class="tech">
          <summary>Technical details</summary>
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
      <p>${esc(label || 'Loading…')}</p></div>`;
  }

  /* ------------------------------------------------------------------ */
  /* Avatars                                                             */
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
  /* Sortable / paginated video table                                    */
  /* ------------------------------------------------------------------ */
  const VIDEO_COLUMNS = [
    { key: 'thumbnail', label: '', sortable: false, width: '116px' },
    { key: 'title', label: 'Title', sortable: true, type: 'text' },
    { key: 'upload_date', label: 'Date', sortable: true, type: 'date', num: true },
    { key: 'view_count', label: 'Views', sortable: true, num: true },
    { key: 'like_count', label: 'Likes', sortable: true, num: true },
    { key: 'comment_count', label: 'Comments', sortable: true, num: true },
    { key: 'duration', label: 'Duration', sortable: true, num: true },
    { key: 'views_per_day', label: 'Views/day', sortable: true, num: true }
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
      if (aMissing) return 1;          // missing always sinks to the bottom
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
        ${emptyState('▤', 'No videos match', 'Try clearing the search or filter.')}`;
    }

    const rows = videos.map((v) => {
      const patterns = (v.title_analysis_short || []).slice(0, 3);
      return `<tr data-video="${esc(v.video_id)}">
        <td>${thumbnail(v.thumbnail_url, v.video_id, 'thumb-sm')}</td>
        <td class="title-cell">
          <span class="title-link" data-video-open="${esc(v.video_id)}">${esc(v.title || 'Untitled')}</span>
          <div class="title-meta">
            ${v.is_short ? '<span class="badge badge-warn" style="padding:1px 7px;font-size:10px">Short</span>' : ''}
            ${v.live_status === 'was_live' ? '<span class="badge" style="padding:1px 7px;font-size:10px">Was live</span>' : ''}
            ${v.detail_level === 'flat' ? '<span class="dim" title="Full metadata could not be fetched for this video">partial data</span>' : ''}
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
      <span>Showing ${from}–${to} of ${total}</span>
      <div class="page-btns">
        <button class="btn btn-sm" data-page="prev" ${page <= 1 ? 'disabled' : ''}>Previous</button>
        <span style="padding:6px 10px">Page ${page} / ${pages}</span>
        <button class="btn btn-sm" data-page="next" ${page >= pages ? 'disabled' : ''}>Next</button>
      </div>
    </div>`;
  }

  /* ------------------------------------------------------------------ */
  /* Modal + toast                                                       */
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
        { label: 'Cancel', class: 'btn-ghost' },
        { label: confirmLabel || 'Confirm', class: 'btn-danger', onClick: onConfirm }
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
      el.style.transform = 'translateX(18px)';
      setTimeout(() => el.remove(), 260);
    }, timeout || 3800);
  }

  global.UI = {
    qualityPill, statCard, statCards, errorPanel, emptyState, loading,
    avatar, thumbnail, videoTable, sortVideos, pagination,
    openModal, closeModal, confirmModal, toast, VIDEO_COLUMNS
  };
})(window);
