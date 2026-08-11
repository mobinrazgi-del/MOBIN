/* Router, global event delegation and shared actions. */
(function (global) {
  'use strict';

  const content = () => document.getElementById('content');
  const state = { route: 'dashboard', params: {} };

  const ROUTE_TITLES = {
    dashboard: ['YouTube Competitor Analyzer', 'Local research dashboard for YouTube channels and videos'],
    add: ['Add Competitor', 'Paste a YouTube channel or video URL to collect real data with yt-dlp'],
    competitors: ['Competitors', 'Every channel you have analyzed, saved locally'],
    compare: ['Compare', 'Select competitors to compare side by side'],
    leaderboard: ['Leaderboard', 'Rank your saved competitors by any metric'],
    export: ['Export', 'Save your collected data as CSV or JSON'],
    settings: ['Settings & System Status', 'Local tools, extraction options and revenue assumptions'],
    competitor: ['Competitor', ''],
    video: ['Video', '']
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
        message: 'This page could not be displayed.',
        hint: 'Try reloading the browser tab.',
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
  /* Global click delegation                                           */
  /* ---------------------------------------------------------------- */
  document.addEventListener('click', async (event) => {
    const target = (sel) => event.target.closest(sel);

    // Sidebar items and the status chip navigate via data-route.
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
      UI.toast('good', 'Export started', 'Saved to your exports folder.');
      return;
    }

    const exportSel = target('[data-export-selected]');
    if (exportSel) {
      window.location.href = `/api/export/json?ids=${exportSel.dataset.exportSelected}`;
      UI.toast('good', 'Export started', 'Saved to your exports folder.');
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
  /* Actions                                                           */
  /* ---------------------------------------------------------------- */
  function promptRename(id, currentName) {
    UI.openModal({
      title: 'Rename competitor',
      body: `<label>Display name</label>
        <input class="input" id="renameInput" value="${Fmt.esc(currentName || '')}" />
        <p class="note" style="margin-top:10px">This only changes the label inside this app.
          The YouTube channel name is left untouched.</p>`,
      buttons: [
        { label: 'Cancel', class: 'btn-ghost' },
        { label: 'Save', class: 'btn-primary', onClick: async () => {
          const value = document.getElementById('renameInput').value.trim();
          if (!value) { UI.toast('bad', 'Name required', ''); return false; }
          try {
            await API.patchCompetitor(id, { display_name: value });
            UI.toast('good', 'Renamed', value);
            go(state.route, state.params, { silent: true });
          } catch (err) { UI.toast('bad', 'Rename failed', err.message); }
        } }
      ]
    });
  }

  function promptDelete(id, name) {
    UI.confirmModal('Delete competitor',
      `Delete "${name}" and all of its collected videos from your local database? This cannot be undone.`,
      async () => {
        try {
          await API.deleteCompetitor(id);
          UI.toast('good', 'Deleted', name);
          refreshCompetitorCount();
          go(state.route === 'competitor' ? 'competitors' : state.route, {}, { silent: true });
        } catch (err) { UI.toast('bad', 'Delete failed', err.message); }
      }, 'Delete');
  }

  function promptRpm(id, current) {
    UI.openModal({
      title: 'Custom RPM for this competitor',
      body: `<label>RPM in USD per 1,000 views</label>
        <input class="input" id="rpmInput" type="number" step="0.1" min="0"
          value="${Fmt.esc(current || '')}" placeholder="Leave empty to use the global RPM" />
        <p class="note" style="margin-top:10px">Revenue figures are estimates derived from this
          number and public view counts. They are not YouTube earnings data.</p>`,
      buttons: [
        { label: 'Cancel', class: 'btn-ghost' },
        { label: 'Save', class: 'btn-primary', onClick: async () => {
          const raw = document.getElementById('rpmInput').value.trim();
          try {
            await API.patchCompetitor(id, { custom_rpm: raw === '' ? null : Number(raw) });
            UI.toast('good', 'RPM updated', raw === '' ? 'Using global RPM' : `RPM ${raw}`);
            go(state.route, state.params, { silent: true });
          } catch (err) { UI.toast('bad', 'Could not save RPM', err.message); }
        } }
      ]
    });
  }

  async function runReanalyze(id) {
    UI.toast('info', 'Re-analyzing…', 'Collecting fresh data from YouTube.');
    try {
      const job = await API.reanalyze(id);
      const finished = await API.pollJob(job.id, null, 1000);
      if (finished.status === 'done') {
        UI.toast('good', 'Re-analysis complete', `${finished.result?.video_count ?? ''} videos updated`);
        go(state.route, state.params, { silent: true });
      } else {
        UI.toast('bad', 'Re-analysis failed', finished.error?.message);
      }
    } catch (err) { UI.toast('bad', 'Re-analysis failed', err.message || String(err)); }
  }

  async function refreshCompetitorCount() {
    try {
      const { competitors } = await API.competitors();
      document.getElementById('navCompetitorCount').textContent = competitors.length;
    } catch (e) { /* offline - leave as is */ }
  }

  async function refreshStatusChip() {
    const dot = document.getElementById('statusDot');
    const text = document.getElementById('statusText');
    try {
      const status = await API.status();
      dot.className = `status-dot ${status.overall}`;
      const ytdlp = status.checks.find((c) => c.name === 'yt-dlp');
      text.textContent = status.overall === 'ready' ? `All tools ready`
        : status.overall === 'warning' ? 'Ready with warnings'
        : 'yt-dlp missing';
      document.getElementById('statusChip').title =
        status.checks.map((c) => `${c.name}: ${c.version || 'not found'}`).join('\n');
      if (ytdlp && ytdlp.status === 'ready') text.textContent = `yt-dlp ${ytdlp.version}`;
    } catch (e) {
      dot.className = 'status-dot missing';
      text.textContent = 'Server unreachable';
    }
  }

  /* ---------------------------------------------------------------- */
  /* Quick analyze box in the top bar                                  */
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
        quickKind.textContent = parsed.kind === 'unknown' ? '' : parsed.kind;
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
  /* Boot                                                              */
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
