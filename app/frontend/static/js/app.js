/* مسیریاب، مدیریت رویدادهای سراسری و کنش‌های مشترک. */
(function (global) {
  'use strict';

  const content = () => document.getElementById('content');
  const state = { route: 'dashboard', params: {} };

  const ROUTE_TITLES = {
    dashboard: ['تحلیلگر رقبای یوتیوب', 'داشبورد تحلیل محلی کانال‌ها و ویدیوهای یوتیوب'],
    add: ['افزودن رقیب', 'نشانی کانال یا ویدیوی یوتیوب را وارد کنید تا داده واقعی با yt-dlp جمع‌آوری شود'],
    competitors: ['رقبا', 'همه کانال‌هایی که تحلیل کرده‌اید، ذخیره‌شده روی همین رایانه'],
    compare: ['مقایسه', 'رقبا را انتخاب کنید تا کنار هم مقایسه شوند'],
    leaderboard: ['جدول رتبه‌بندی', 'رقبای ذخیره‌شده را بر پایه هر شاخصی رتبه‌بندی کنید'],
    export: ['خروجی گرفتن', 'داده‌های جمع‌آوری‌شده را به صورت CSV یا JSON ذخیره کنید'],
    settings: ['تنظیمات و وضعیت سیستم', 'ابزارهای محلی، گزینه‌های دریافت داده و فرض‌های درآمد'],
    competitor: ['رقیب', ''],
    video: ['ویدیو', '']
  };

  function setTitle(title, subtitle) {
    document.getElementById('pageTitle').textContent = title;
    document.getElementById('pageSubtitle').textContent = subtitle || '';
  }

  function setActiveNav(route) {
    const navRoute = ['competitor', 'video'].includes(route) ? 'competitors' : route;
    document.querySelectorAll('.nav-item').forEach((item) =>
      item.classList.toggle('active', item.dataset.route === navRoute));
  }

  async function go(route, params, options) {
    const view = Views[route];
    if (!view) return go('dashboard');
    state.route = route;
    state.params = params || {};
    setActiveNav(route);
    const [title, subtitle] = ROUTE_TITLES[route] || [route, ''];
    setTitle(title, subtitle);
    if (!options || !options.silent) {
      const hash = buildHash(route, state.params);
      if (location.hash !== hash) history.pushState({ route, params }, '', hash);
    }
    window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
    try {
      await view.render(content(), state.params);
    } catch (err) {
      console.error(err);
      content().innerHTML = UI.errorPanel({
        message: 'نمایش این صفحه ممکن نشد.',
        hint: 'تب مرورگر را دوباره بارگذاری کنید.',
        technical: (err && err.stack) || String(err)
      });
    }
  }

  function buildHash(route, params) {
    const query = Object.entries(params || {})
      .filter(([, v]) => v !== undefined && v !== null && v !== '')
      .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
    return `#/${route}${query ? '?' + query : ''}`;
  }

  function parseHash() {
    const raw = location.hash.replace(/^#\/?/, '');
    if (!raw) return { route: 'dashboard', params: {} };
    const [route, query] = raw.split('?');
    const params = {};
    (query || '').split('&').filter(Boolean).forEach((pair) => {
      const [k, v] = pair.split('=');
      params[k] = decodeURIComponent(v || '');
    });
    if (params.id) params.id = Number(params.id);
    if (params.competitorId) params.competitorId = Number(params.competitorId);
    return { route: Views[route] ? route : 'dashboard', params };
  }

  /* ---------------------------------------------------------------- */
  /* مدیریت سراسری کلیک‌ها                                              */
  /* ---------------------------------------------------------------- */
  document.addEventListener('click', async (event) => {
    const target = (sel) => event.target.closest(sel);

    // آیتم‌های نوار کناری و نشانگر وضعیت با data-route جابه‌جا می‌شوند.
    const routeBtn = target('.nav-item[data-route], .status-chip[data-route]');
    if (routeBtn) { go(routeBtn.dataset.route); return; }

    const navBtn = target('[data-nav]');
    if (navBtn) { go(navBtn.dataset.nav); return; }

    const compBtn = target('[data-competitor]');
    if (compBtn && !target('[data-rename]') && !target('[data-delete]')
        && !target('[data-reanalyze]') && !compBtn.dataset.videoOpen) {
      go('competitor', { id: Number(compBtn.dataset.competitor) });
      return;
    }

    const openComp = target('[data-open-competitor]');
    if (openComp) { go('competitor', { id: Number(openComp.dataset.openCompetitor) }); return; }

    const openVid = target('[data-open-video]');
    if (openVid) {
      go('video', { videoId: openVid.dataset.openVideo,
                    competitorId: Number(openVid.dataset.competitor) || undefined });
      return;
    }

    const videoLink = target('[data-video-open]');
    if (videoLink) {
      go('video', { videoId: videoLink.dataset.videoOpen,
                    competitorId: Number(videoLink.dataset.competitor) || undefined });
      return;
    }

    const rename = target('[data-rename]');
    if (rename) { promptRename(Number(rename.dataset.rename), rename.dataset.name); return; }

    const del = target('[data-delete]');
    if (del) { promptDelete(Number(del.dataset.delete), del.dataset.name); return; }

    const re = target('[data-reanalyze]');
    if (re) { runReanalyze(Number(re.dataset.reanalyze)); return; }

    const rpm = target('[data-set-rpm]');
    if (rpm) { promptRpm(Number(rpm.dataset.setRpm), rpm.dataset.rpm); return; }

    const exportOne = target('[data-export-one]');
    if (exportOne) {
      window.location.href = `/api/export/json?ids=${exportOne.dataset.exportOne}`;
      UI.toast('good', 'خروجی گرفتن آغاز شد', 'در پوشه خروجی‌های شما ذخیره شد.');
      return;
    }

    const exportSel = target('[data-export-selected]');
    if (exportSel) {
      window.location.href = `/api/export/json?ids=${exportSel.dataset.exportSelected}`;
      UI.toast('good', 'خروجی گرفتن آغاز شد', 'در پوشه خروجی‌های شما ذخیره شد.');
      return;
    }

    if (target('[data-analyze-another]')) {
      go('add');
      return;
    }
  });

  document.getElementById('modalClose').addEventListener('click', UI.closeModal);
  document.getElementById('modalBackdrop').addEventListener('click', (e) => {
    if (e.target.id === 'modalBackdrop') UI.closeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !document.getElementById('modalBackdrop').hidden) UI.closeModal();
  });

  /* ---------------------------------------------------------------- */
  /* کنش‌ها                                                             */
  /* ---------------------------------------------------------------- */
  function promptRename(id, currentName) {
    UI.openModal({
      title: 'تغییر نام رقیب',
      body: `<label>نام نمایشی</label>
        <input class="input" id="renameInput" value="${Fmt.esc(currentName || '')}" />
        <p class="note" style="margin-top:10px">این کار فقط برچسب داخل همین برنامه را عوض می‌کند.
          نام کانال در یوتیوب دست‌نخورده می‌ماند.</p>`,
      buttons: [
        { label: 'انصراف', class: 'btn-ghost' },
        { label: 'ذخیره', class: 'btn-primary', onClick: async () => {
          const value = document.getElementById('renameInput').value.trim();
          if (!value) { UI.toast('bad', 'نام لازم است', ''); return false; }
          try {
            await API.patchCompetitor(id, { display_name: value });
            UI.toast('good', 'نام تغییر کرد', value);
            go(state.route, state.params, { silent: true });
          } catch (err) { UI.toast('bad', 'تغییر نام ناموفق بود', err.message); }
        } }
      ]
    });
  }

  function promptDelete(id, name) {
    UI.confirmModal('حذف رقیب',
      `«${name}» و همه ویدیوهای جمع‌آوری‌شده‌اش از پایگاه داده محلی حذف شوند؟ این کار برگشت‌پذیر نیست.`,
      async () => {
        try {
          await API.deleteCompetitor(id);
          UI.toast('good', 'حذف شد', name);
          refreshCompetitorCount();
          go(state.route === 'competitor' ? 'competitors' : state.route, {}, { silent: true });
        } catch (err) { UI.toast('bad', 'حذف ناموفق بود', err.message); }
      }, 'حذف');
  }

  function promptRpm(id, current) {
    UI.openModal({
      title: 'RPM اختصاصی این رقیب',
      body: `<label>RPM به دلار به ازای هر ۱۰۰۰ بازدید</label>
        <input class="input" id="rpmInput" type="number" step="0.1" min="0"
          value="${Fmt.esc(current || '')}" placeholder="خالی بگذارید تا RPM سراسری استفاده شود" />
        <p class="note" style="margin-top:10px">ارقام درآمد، برآوردی از روی همین عدد و بازدیدهای
          عمومی هستند. این‌ها داده درآمد یوتیوب نیستند.</p>`,
      buttons: [
        { label: 'انصراف', class: 'btn-ghost' },
        { label: 'ذخیره', class: 'btn-primary', onClick: async () => {
          const raw = document.getElementById('rpmInput').value.trim();
          try {
            await API.patchCompetitor(id, { custom_rpm: raw === '' ? null : Number(raw) });
            UI.toast('good', 'RPM به‌روز شد',
              raw === '' ? 'از RPM سراسری استفاده می‌شود' : `RPM ${Fmt.faDigits(raw)}`);
            go(state.route, state.params, { silent: true });
          } catch (err) { UI.toast('bad', 'ذخیره RPM ممکن نشد', err.message); }
        } }
      ]
    });
  }

  async function runReanalyze(id) {
    UI.toast('info', 'در حال تحلیل دوباره…', 'دریافت داده تازه از یوتیوب.');
    try {
      const job = await API.reanalyze(id);
      const finished = await API.pollJob(job.id, null, 1000);
      if (finished.status === 'done') {
        UI.toast('good', 'تحلیل دوباره کامل شد',
          `${Fmt.faDigits(finished.result?.video_count ?? '')} ویدیو به‌روز شد`);
        go(state.route, state.params, { silent: true });
      } else {
        UI.toast('bad', 'تحلیل دوباره ناموفق بود', finished.error?.message);
      }
    } catch (err) { UI.toast('bad', 'تحلیل دوباره ناموفق بود', err.message || String(err)); }
  }

  async function refreshCompetitorCount() {
    try {
      const { competitors } = await API.competitors();
      document.getElementById('navCompetitorCount').textContent = Fmt.faDigits(competitors.length);
    } catch (e) { /* آفلاین - همان مقدار قبلی بماند */ }
  }

  async function refreshStatusChip() {
    const dot = document.getElementById('statusDot');
    const text = document.getElementById('statusText');
    try {
      const status = await API.status();
      dot.className = `status-dot ${status.overall}`;
      const ytdlp = status.checks.find((c) => c.name === 'yt-dlp');
      text.textContent = status.overall === 'ready' ? 'همه ابزارها آماده‌اند'
        : status.overall === 'warning' ? 'آماده، با هشدار'
        : 'yt-dlp نصب نیست';
      document.getElementById('statusChip').title =
        status.checks.map((c) => `${c.name}: ${c.version || 'پیدا نشد'}`).join('\n');
      if (ytdlp && ytdlp.status === 'ready') text.textContent = `yt-dlp ${ytdlp.version}`;
    } catch (e) {
      dot.className = 'status-dot missing';
      text.textContent = 'سرور در دسترس نیست';
    }
  }

  /* ---------------------------------------------------------------- */
  /* جعبه تحلیل سریع در نوار بالا                                       */
  /* ---------------------------------------------------------------- */
  const quickInput = document.getElementById('quickUrl');
  const quickKind = document.getElementById('quickKind');
  let quickTimer;
  quickInput.addEventListener('input', () => {
    clearTimeout(quickTimer);
    const value = quickInput.value.trim();
    if (!value) { quickKind.textContent = ''; return; }
    quickTimer = setTimeout(async () => {
      try {
        const parsed = await API.detect(value);
        const KIND_FA = { channel: 'کانال', video: 'ویدیو', playlist: 'پلی‌لیست' };
        quickKind.textContent = KIND_FA[parsed.kind] || '';
      } catch (e) { quickKind.textContent = ''; }
    }, 300);
  });

  function quickAnalyze() {
    const url = quickInput.value.trim();
    if (!url) { go('add'); return; }
    quickInput.value = '';
    quickKind.textContent = '';
    go('add', { url, autostart: true });
  }
  document.getElementById('quickAnalyze').addEventListener('click', quickAnalyze);
  quickInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') quickAnalyze(); });

  /* ---------------------------------------------------------------- */
  /* راه‌اندازی                                                          */
  /* ---------------------------------------------------------------- */
  window.addEventListener('popstate', () => {
    const { route, params } = parseHash();
    go(route, params, { silent: true });
  });

  global.App = { go, setTitle, refreshCompetitorCount, refreshStatusChip, state };

  const initial = parseHash();
  go(initial.route, initial.params, { silent: true });
  refreshStatusChip();
  refreshCompetitorCount();
  setInterval(refreshStatusChip, 60000);
})(window);
