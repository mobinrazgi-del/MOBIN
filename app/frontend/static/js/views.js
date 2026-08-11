/* Screen renderers. Each view exports render(container, params) and may attach
   its own event handlers. All data comes from the local API - nothing is mocked. */
(function (global) {
  'use strict';

  const esc = (t) => Fmt.esc(t);
  const Views = {};

  /* ================================================================== */
  /* DASHBOARD                                                           */
  /* ================================================================== */
  Views.dashboard = {
    title: 'Dashboard',
    subtitle: 'Local research dashboard for YouTube channels and videos',
    async render(el) {
      el.innerHTML = UI.loading('Loading your local data…');
      let data, status;
      try {
        [data, status] = await Promise.all([API.competitors(), API.status()]);
      } catch (err) {
        el.innerHTML = UI.errorPanel(err);
        return;
      }
      const competitors = data.competitors || [];
      const settings = data.settings || {};

      if (!competitors.length) {
        el.innerHTML = `
          ${statusBanner(status)}
          ${UI.emptyState('◧', 'No competitors analyzed yet',
            'Paste a YouTube channel or video URL to collect real data with yt-dlp. Everything is stored locally on this computer.',
            `<button class="btn btn-primary btn-lg" data-nav="add">Add your first competitor</button>`)}
          ${howItWorks()}`;
        return;
      }

      // Aggregate across everything stored locally.
      const totals = {
        competitors: competitors.length,
        videos: competitors.reduce((a, c) => a + (c.stored_videos || 0), 0),
        subs: sumDefined(competitors.map((c) => c.subscriber_count)),
        views: sumDefined(competitors.map((c) => c.total_views))
      };
      const withAvg = competitors
        .map((c) => ({ c, v: (c.metrics_summary || {}).avg_views }))
        .filter((x) => typeof x.v === 'number')
        .sort((a, b) => b.v - a.v);

      el.innerHTML = `
        ${statusBanner(status)}
        <div class="section">
          <div class="grid grid-4">
            <div class="stat"><div class="stat-label">Competitors tracked ${UI.qualityPill('calculated')}</div>
              <div class="stat-value">${totals.competitors}</div>
              <div class="stat-foot">Saved in your local database</div></div>
            <div class="stat"><div class="stat-label">Videos collected ${UI.qualityPill('collected')}</div>
              <div class="stat-value">${Fmt.num(totals.videos)}</div>
              <div class="stat-foot">Across all analyzed channels</div></div>
            <div class="stat"><div class="stat-label">Combined subscribers ${UI.qualityPill('collected')}</div>
              <div class="stat-value ${totals.subs === null ? 'na' : ''}">${esc(Fmt.compact(totals.subs))}</div>
              <div class="stat-foot">Only channels that publish this number</div></div>
            <div class="stat"><div class="stat-label">Combined channel views ${UI.qualityPill('collected')}</div>
              <div class="stat-value ${totals.views === null ? 'na' : ''}">${esc(Fmt.compact(totals.views))}</div>
              <div class="stat-foot">Lifetime totals where published</div></div>
          </div>
        </div>

        <div class="section">
          <div class="section-head">
            <div><div class="section-title">Average views by competitor</div>
              <div class="section-sub">Calculated from the recent uploads collected for each channel</div></div>
            <button class="btn btn-sm" data-nav="compare">Compare competitors</button>
          </div>
          <div class="card chart-card">
            ${Charts.barChart(withAvg.map((x) => ({ label: x.c.display_name, value: x.v })),
              { emptyMessage: 'No view data collected yet.' })}
          </div>
        </div>

        <div class="section">
          <div class="section-head">
            <div><div class="section-title">Your competitors</div>
              <div class="section-sub">Click a card to open the full breakdown</div></div>
            <button class="btn btn-sm" data-nav="competitors">View all</button>
          </div>
          <div class="grid grid-3">
            ${competitors.slice(0, 6).map((c) => competitorCard(c, settings)).join('')}
          </div>
        </div>`;
    }
  };

  function statusBanner(status) {
    if (!status || status.overall === 'ready') return '';
    const missing = (status.checks || []).filter((c) => c.status === 'missing');
    if (missing.length) {
      return `<div class="alert alert-error" style="margin-bottom:20px">
        <div class="alert-icon">❌</div><div>
        <div class="alert-title">${esc(missing.map((m) => m.name).join(', '))} not found</div>
        <div class="alert-body">Analysis cannot run until this is installed.
          Open System Status for the exact command.</div>
        <div style="margin-top:10px"><button class="btn btn-sm" data-nav="settings">Open System Status</button></div>
        </div></div>`;
    }
    return '';
  }

  function howItWorks() {
    return `<div class="section" style="margin-top:22px">
      <div class="grid grid-3">
        <div class="card"><div class="card-title">1 · Paste a URL</div>
          <p class="note" style="margin:8px 0 0">Any YouTube channel (<span class="mono">youtube.com/@name</span>)
          or video (<span class="mono">watch?v=…</span>) URL.</p></div>
        <div class="card"><div class="card-title">2 · yt-dlp collects the data</div>
          <p class="note" style="margin:8px 0 0">Public metadata only. No login, no cookies,
          nothing uploaded anywhere.</p></div>
        <div class="card"><div class="card-title">3 · Explore and export</div>
          <p class="note" style="margin:8px 0 0">Metrics, top videos, comparisons and
          CSV/JSON exports - all saved on this computer.</p></div>
      </div></div>`;
  }

  function sumDefined(values) {
    const valid = values.filter((v) => typeof v === 'number');
    return valid.length ? valid.reduce((a, b) => a + b, 0) : null;
  }

  function competitorCard(c, settings) {
    const m = c.metrics_summary || {};
    const rev = c.revenue && c.revenue._summary ? c.revenue._summary : {};
    return `<div class="card card-hover comp-card" data-competitor="${c.id}" style="cursor:pointer">
      <div class="comp-head">
        ${UI.avatar(c.avatar_url, c.display_name)}
        <div style="flex:1;min-width:0">
          <div class="comp-name">${esc(Fmt.truncate(c.display_name, 34))}</div>
          <div class="comp-handle">${esc(c.handle || c.channel_name || '')}</div>
        </div>
        ${c.is_verified ? '<span class="badge badge-accent" title="Verified channel">✓</span>' : ''}
      </div>
      <div class="comp-stats">
        <div class="mini-stat"><div class="mini-label">Subs</div>
          <div class="mini-value ${Fmt.isMissing(c.subscriber_count) ? 'na' : ''}">${esc(Fmt.compact(c.subscriber_count))}</div></div>
        <div class="mini-stat"><div class="mini-label">Avg views</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">Videos/mo</div>
          <div class="mini-value ${Fmt.isMissing(m.videos_per_month) ? 'na' : ''}">${esc(Fmt.compact(m.videos_per_month))}</div></div>
      </div>
      ${rev.est_monthly_revenue !== undefined ? `<div class="note">
        Est. monthly revenue: <strong>${esc(Fmt.money(rev.est_monthly_revenue, c.revenue.currency))}</strong>
        ${UI.qualityPill('estimated')}</div>` : ''}
      <div class="note">${c.stored_videos || 0} videos analyzed ·
        updated ${esc(Fmt.relative(c.last_analyzed_at))}</div>
    </div>`;
  }

  /* ================================================================== */
  /* ADD COMPETITOR                                                      */
  /* ================================================================== */
  Views.add = {
    title: 'Add Competitor',
    subtitle: 'Paste a YouTube channel or video URL to collect real data with yt-dlp',
    async render(el, params) {
      el.innerHTML = `
        <div class="hero">
          <h2>Analyze a YouTube channel or video</h2>
          <p>Paste any public YouTube URL. The app uses yt-dlp locally to collect public
             metadata, calculates metrics and saves the result to your local database.</p>
          <div class="url-row">
            <input type="text" class="url-input" id="addUrl" spellcheck="false" autocomplete="off"
              placeholder="Paste YouTube channel or video URL..." value="${esc(params?.url || '')}" />
            <button class="btn btn-primary btn-lg" id="addAnalyze">Analyze</button>
          </div>
          <div class="url-hints">
            <span>Channel: <code>youtube.com/@channelname</code></span>
            <span>Video: <code>youtube.com/watch?v=VIDEOID</code></span>
            <span id="detectHint"></span>
          </div>
        </div>
        <div id="progressArea"></div>
        <div id="recentArea"></div>`;

      const input = el.querySelector('#addUrl');
      const button = el.querySelector('#addAnalyze');
      const hint = el.querySelector('#detectHint');

      const detect = () => {
        const value = input.value.trim();
        if (!value) { hint.innerHTML = ''; return; }
        API.detect(value).then((parsed) => {
          const map = {
            channel: '<span class="badge badge-accent">Channel detected</span>',
            video: '<span class="badge badge-accent">Video detected</span>',
            playlist: '<span class="badge badge-accent">Playlist detected</span>',
            unknown: '<span class="badge badge-warn">Not recognised as a YouTube URL</span>'
          };
          hint.innerHTML = map[parsed.kind] || '';
        }).catch(() => { hint.innerHTML = ''; });
      };
      let debounce;
      input.addEventListener('input', () => {
        clearTimeout(debounce);
        debounce = setTimeout(detect, 320);
      });
      if (input.value) detect();

      const run = () => Views.add.startAnalysis(input.value.trim(), el);
      button.addEventListener('click', run);
      input.addEventListener('keydown', (e) => { if (e.key === 'Enter') run(); });
      input.focus();

      renderRecentJobs(el.querySelector('#recentArea'));
      if (params?.autostart && params.url) run();
    },

    async startAnalysis(url, el) {
      const area = el.querySelector('#progressArea');
      const button = el.querySelector('#addAnalyze');
      if (!url) {
        UI.toast('bad', 'Nothing to analyze', 'Paste a YouTube URL first.');
        return;
      }
      button.disabled = true;
      button.innerHTML = '<span class="spinner"></span> Analyzing';

      let job;
      try {
        job = await API.analyze(url);
      } catch (err) {
        area.innerHTML = UI.errorPanel(err);
        button.disabled = false;
        button.textContent = 'Analyze';
        return;
      }

      const draw = (j) => {
        area.innerHTML = `<div class="card progress-panel">
          <div class="card-head">
            <div><div class="card-title">${j.status === 'running' ? 'Analyzing…'
              : j.status === 'done' ? 'Analysis complete' : 'Analysis failed'}</div>
              <div class="card-sub mono">${esc(Fmt.truncate(j.url, 74))}</div></div>
            <span class="badge ${j.status === 'done' ? 'badge-good' : j.status === 'failed' ? 'badge-bad' : 'badge-accent'}">
              ${esc(j.kind)}</span>
          </div>
          <div class="progress-bar"><div class="progress-fill" style="width:${(j.progress * 100).toFixed(0)}%"></div></div>
          <div class="steps">${j.steps.map((s) => `
            <div class="step ${s.status}">
              <span class="step-icon">${s.status === 'done' ? '✓' : s.status === 'failed' ? '✕' : ''}</span>
              <span>${esc(s.label)}</span>
              ${s.detail ? `<span class="step-detail">${esc(Fmt.truncate(s.detail, 46))}</span>` : ''}
            </div>`).join('')}</div>
          <div id="jobOutcome"></div>
        </div>`;
      };
      draw(job);

      try {
        const finished = await API.pollJob(job.id, draw, 850);
        const outcome = area.querySelector('#jobOutcome');
        if (finished.status === 'failed') {
          outcome.innerHTML = `<div style="margin-top:16px">${UI.errorPanel(finished.error)}</div>`;
          UI.toast('bad', 'Analysis failed', finished.error?.message);
        } else {
          const r = finished.result || {};
          UI.toast('good', 'Analysis complete',
            r.kind === 'channel'
              ? `${r.channel?.channel_name || 'Channel'} · ${r.video_count} videos`
              : r.video?.title || 'Video analyzed');
          outcome.innerHTML = `<div style="margin-top:16px;display:flex;gap:9px;flex-wrap:wrap">
            ${r.kind === 'channel'
              ? `<button class="btn btn-primary" data-open-competitor="${r.competitor_id}">Open competitor dashboard</button>`
              : `<button class="btn btn-primary" data-open-video="${esc(r.video_id)}"
                   data-competitor="${r.competitor_id || ''}">Open video details</button>`}
            <button class="btn" data-nav="competitors">View all competitors</button>
            <button class="btn btn-ghost" data-analyze-another>Analyze another URL</button>
          </div>`;
          global.App.refreshCompetitorCount();
        }
      } catch (err) {
        area.innerHTML = UI.errorPanel(err);
      } finally {
        button.disabled = false;
        button.textContent = 'Analyze';
        renderRecentJobs(el.querySelector('#recentArea'));
      }
    }
  };

  async function renderRecentJobs(container) {
    if (!container) return;
    try {
      const { jobs } = await API.jobs();
      const past = (jobs || []).filter((j) => j.status === 'done' || j.status === 'failed');
      if (!past.length) { container.innerHTML = ''; return; }
      container.innerHTML = `<div class="section" style="margin-top:22px">
        <div class="section-head"><div><div class="section-title">Recent analyses</div>
          <div class="section-sub">This session</div></div></div>
        <div class="card"><div class="steps">${past.slice(0, 6).map((j) => `
          <div class="step ${j.status === 'done' ? 'done' : 'failed'}">
            <span class="step-icon">${j.status === 'done' ? '✓' : '✕'}</span>
            <span class="mono">${esc(Fmt.truncate(j.url, 62))}</span>
            <span class="step-detail">${j.status === 'done'
              ? esc(j.result?.channel?.channel_name || j.result?.video?.title || 'done')
              : esc(Fmt.truncate(j.error?.message || 'failed', 40))}</span>
          </div>`).join('')}</div></div></div>`;
    } catch (e) { container.innerHTML = ''; }
  }

  /* ================================================================== */
  /* COMPETITORS LIST                                                    */
  /* ================================================================== */
  Views.competitors = {
    title: 'Competitors',
    subtitle: 'Every channel you have analyzed, saved locally',
    async render(el) {
      el.innerHTML = UI.loading('Loading competitors…');
      let data;
      try { data = await API.competitors(); } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];
      if (!competitors.length) {
        el.innerHTML = UI.emptyState('☰', 'No competitors saved',
          'Analyze a YouTube channel and it will be stored here automatically.',
          `<button class="btn btn-primary" data-nav="add">Add Competitor</button>`);
        return;
      }
      el.innerHTML = `
        <div class="toolbar">
          <input class="search-input" id="compSearch" placeholder="Search competitors…" />
          <select class="input" id="compSort">
            <option value="recent">Recently analyzed</option>
            <option value="name">Name (A–Z)</option>
            <option value="subs">Subscribers</option>
            <option value="avg">Average views</option>
          </select>
          <div class="spacer"></div>
          <button class="btn" data-nav="compare">Compare</button>
          <button class="btn btn-primary" data-nav="add">Add Competitor</button>
        </div>
        <div class="grid grid-3" id="compGrid"></div>`;

      const grid = el.querySelector('#compGrid');
      const search = el.querySelector('#compSearch');
      const sort = el.querySelector('#compSort');

      const paint = () => {
        const q = search.value.trim().toLowerCase();
        let list = competitors.filter((c) =>
          !q || (c.display_name || '').toLowerCase().includes(q)
             || (c.channel_name || '').toLowerCase().includes(q)
             || (c.handle || '').toLowerCase().includes(q));
        const key = sort.value;
        list = [...list].sort((a, b) => {
          if (key === 'name') return (a.display_name || '').localeCompare(b.display_name || '');
          if (key === 'subs') return (b.subscriber_count || -1) - (a.subscriber_count || -1);
          if (key === 'avg') return ((b.metrics_summary || {}).avg_views || -1)
                                  - ((a.metrics_summary || {}).avg_views || -1);
          return String(b.last_analyzed_at || '').localeCompare(String(a.last_analyzed_at || ''));
        });
        grid.innerHTML = list.length
          ? list.map((c) => detailedCompetitorCard(c, data.settings)).join('')
          : UI.emptyState('◌', 'No matches', 'No competitor matches that search.');
      };
      search.addEventListener('input', paint);
      sort.addEventListener('change', paint);
      paint();
    }
  };

  function detailedCompetitorCard(c, settings) {
    const m = c.metrics_summary || {};
    return `<div class="card card-hover comp-card">
      <div class="comp-head" data-competitor="${c.id}" style="cursor:pointer">
        ${UI.avatar(c.avatar_url, c.display_name)}
        <div style="flex:1;min-width:0">
          <div class="comp-name">${esc(Fmt.truncate(c.display_name, 30))}</div>
          <div class="comp-handle">${esc(c.handle || c.channel_name || '')}
            ${c.country ? ` · ${esc(c.country)}` : ''}</div>
        </div>
      </div>
      <div class="comp-stats">
        <div class="mini-stat"><div class="mini-label">Subs</div>
          <div class="mini-value ${Fmt.isMissing(c.subscriber_count) ? 'na' : ''}">${esc(Fmt.compact(c.subscriber_count))}</div></div>
        <div class="mini-stat"><div class="mini-label">Avg views</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">Median</div>
          <div class="mini-value ${Fmt.isMissing(m.median_views) ? 'na' : ''}">${esc(Fmt.compact(m.median_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">Views/day</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views_per_day) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views_per_day))}</div></div>
        <div class="mini-stat"><div class="mini-label">Videos/mo</div>
          <div class="mini-value ${Fmt.isMissing(m.videos_per_month) ? 'na' : ''}">${esc(Fmt.compact(m.videos_per_month))}</div></div>
        <div class="mini-stat"><div class="mini-label">Shorts</div>
          <div class="mini-value ${Fmt.isMissing(m.shorts_ratio) ? 'na' : ''}">${
            Fmt.isMissing(m.shorts_ratio) ? Fmt.NA : esc(m.shorts_ratio + '%')}</div></div>
      </div>
      <div class="note">${c.stored_videos || 0} videos · updated ${esc(Fmt.relative(c.last_analyzed_at))}</div>
      <div class="comp-actions">
        <button class="btn btn-sm" data-competitor="${c.id}">Open</button>
        <button class="btn btn-sm" data-reanalyze="${c.id}">Re-analyze</button>
        <button class="btn btn-sm" data-rename="${c.id}" data-name="${esc(c.display_name)}">Rename</button>
        <button class="btn btn-sm btn-danger" data-delete="${c.id}" data-name="${esc(c.display_name)}">Delete</button>
      </div>
    </div>`;
  }

  /* ================================================================== */
  /* COMPETITOR DETAIL                                                   */
  /* ================================================================== */
  const tableState = { sortKey: 'view_count', sortDir: 'desc', page: 1, pageSize: 15,
                       search: '', filter: 'all' };

  Views.competitor = {
    title: 'Competitor',
    subtitle: '',
    async render(el, params) {
      el.innerHTML = UI.loading('Loading competitor…');
      let data;
      try { data = await API.competitor(params.id); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const { competitor: c, videos, metrics, revenue, settings } = data;
      global.App.setTitle(c.display_name, c.handle || c.channel_url || '');
      Object.assign(tableState, { page: 1, search: '', filter: 'all',
                                  sortKey: 'view_count', sortDir: 'desc' });

      const summary = metrics._summary || {};
      const titlePatterns = metrics._titles || {};
      const currency = revenue?.currency || 'USD';

      el.innerHTML = `
        <div class="breadcrumb">
          <button data-nav="competitors">Competitors</button><span>›</span>
          <span>${esc(c.display_name)}</span>
        </div>

        <div class="card" style="margin-bottom:20px">
          <div class="comp-head" style="align-items:center">
            ${UI.avatar(c.avatar_url, c.display_name)}
            <div style="flex:1;min-width:0">
              <div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap">
                <h2 style="font-size:18px">${esc(c.display_name)}</h2>
                ${c.is_verified ? '<span class="badge badge-accent">✓ Verified</span>' : ''}
                ${c.country ? `<span class="badge">${esc(c.country)}</span>` : ''}
              </div>
              <div class="comp-handle">
                ${c.channel_url ? `<a href="${esc(c.channel_url)}" target="_blank" rel="noopener">${esc(c.handle || c.channel_url)}</a>` : esc(c.handle || '')}
                · analyzed ${esc(Fmt.relative(c.last_analyzed_at))}
              </div>
            </div>
            <div class="comp-actions">
              <button class="btn btn-sm" data-reanalyze="${c.id}">Re-analyze</button>
              <button class="btn btn-sm" data-rename="${c.id}" data-name="${esc(c.display_name)}">Rename</button>
              <button class="btn btn-sm" data-export-one="${c.id}">Export</button>
            </div>
          </div>
          ${c.description ? `<details class="tech" style="margin-top:12px">
            <summary>Channel description</summary>
            <div class="desc-box" style="margin-top:9px">${esc(Fmt.truncate(c.description, 2600))}</div>
          </details>` : ''}
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Channel metrics</div>
            <div class="section-sub">Green = collected from YouTube · Blue = calculated by this app</div></div></div>
          <div class="grid grid-4">
            ${UI.statCards(metrics, ['subscriber_count', 'total_views', 'video_count', 'sample_size'])}
          </div>
          <div class="grid grid-4" style="margin-top:14px">
            ${UI.statCards(metrics, ['avg_views', 'median_views', 'max_views', 'min_views'])}
          </div>
          <div class="grid grid-4" style="margin-top:14px">
            ${UI.statCards(metrics, ['avg_views_per_day', 'videos_per_month', 'upload_frequency_days', 'avg_duration'])}
          </div>
          <div class="grid grid-4" style="margin-top:14px">
            ${UI.statCards(metrics, ['engagement_rate', 'like_rate', 'comment_rate', 'views_per_subscriber'])}
          </div>
          <div class="grid grid-4" style="margin-top:14px">
            ${UI.statCards(metrics, ['shorts_ratio', 'trend', 'trend_change_pct', 'est_channel_monthly_views'])}
          </div>
        </div>

        ${revenue?.enabled ? `<div class="section">
          <div class="section-head"><div><div class="section-title">Estimated revenue</div>
            <div class="section-sub">${esc(revenue.disclaimer)} · RPM ${esc(String(revenue.rpm))} ${esc(currency)}</div></div>
            <button class="btn btn-sm" data-set-rpm="${c.id}" data-rpm="${c.custom_rpm ?? ''}">Set custom RPM</button>
          </div>
          <div class="grid grid-4">${UI.statCards(revenue.metrics,
            Object.keys(revenue.metrics), { currency })}</div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">Performance charts</div>
            <div class="section-sub">Built from the ${videos.length} videos collected for this channel</div></div></div>
          <div class="grid grid-2">
            <div class="card chart-card">
              <div class="card-title">Views over time</div>
              <div class="card-sub">Each dot is one video · dashed line is a least-squares trend</div>
              <div style="margin-top:14px">${Charts.scatterChart(videos
                .filter((v) => v.timestamp && typeof v.view_count === 'number')
                .map((v) => ({ x: v.timestamp * 1000, y: v.view_count, label: v.title })))}</div>
            </div>
            <div class="card chart-card">
              <div class="card-title">View distribution</div>
              <div class="card-sub">How many videos fall into each view range</div>
              <div style="margin-top:14px">${Charts.histogram(
                videos.map((v) => v.view_count).filter((v) => typeof v === 'number'))}</div>
            </div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Top performing videos</div>
            <div class="section-sub">Top 10 · switch the ranking metric</div></div>
            <select class="input" id="topSort">
              <option value="view_count">Views</option>
              <option value="like_count">Likes</option>
              <option value="comment_count">Comments</option>
              <option value="views_per_day">Views/day</option>
              <option value="timestamp">Upload date</option>
              <option value="duration">Duration</option>
            </select>
          </div>
          <div id="topVideos"></div>
        </div>

        ${titlePatterns.patterns?.length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">Observed title patterns</div>
            <div class="section-sub">Rule-based wording analysis across ${titlePatterns.analyzed_titles} titles ·
              average length ${esc(String(titlePatterns.avg_title_length ?? Fmt.NA))} characters.
              Descriptive only - not a claim about why videos performed.</div></div></div>
          <div class="card"><div class="tag-row">
            ${titlePatterns.patterns.map((p) => `<span class="tag">${esc(p.label)}
              <strong>${p.count}</strong> <span class="dim">(${p.share}%)</span></span>`).join('')}
          </div></div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">All videos</div>
            <div class="section-sub">Search, sort, filter and page through everything collected</div></div></div>
          <div class="toolbar">
            <input class="search-input" id="videoSearch" placeholder="Search titles…" />
            <select class="input" id="videoFilter">
              <option value="all">All videos</option>
              <option value="long">Long-form only</option>
              <option value="short">Shorts only</option>
              <option value="recent">Last 30 days</option>
              <option value="top">Top 25% by views</option>
            </select>
            <select class="input" id="pageSize">
              <option value="15">15 per page</option>
              <option value="25">25 per page</option>
              <option value="50">50 per page</option>
            </select>
            <div class="spacer"></div>
            <span class="note" id="videoCount"></span>
          </div>
          <div id="videoTableArea"></div>
        </div>`;

      // --- top videos ---
      const topSelect = el.querySelector('#topSort');
      const paintTop = () => {
        const key = topSelect.value;
        const ranked = [...videos]
          .filter((v) => !Fmt.isMissing(v[key]))
          .sort((a, b) => (b[key] || 0) - (a[key] || 0))
          .slice(0, 10);
        el.querySelector('#topVideos').innerHTML = ranked.length
          ? `<div class="table-wrap"><table><thead><tr>
              <th style="width:44px">#</th><th style="width:120px"></th><th>Title</th>
              <th class="num">Views</th><th class="num">Likes</th><th class="num">Comments</th>
              <th class="num">Date</th><th class="num">Duration</th><th class="num">Views/day</th>
            </tr></thead><tbody>${ranked.map((v, i) => `
              <tr><td class="dim">${i + 1}</td>
                <td>${UI.thumbnail(v.thumbnail_url, v.video_id, 'thumb-sm')}</td>
                <td class="title-cell"><span class="title-link" data-video-open="${esc(v.video_id)}"
                  data-competitor="${c.id}">${esc(v.title || 'Untitled')}</span>
                  ${v.is_short ? '<div class="title-meta"><span class="badge badge-warn" style="padding:1px 7px;font-size:10px">Short</span></div>' : ''}</td>
                <td class="num">${esc(Fmt.compact(v.view_count))}</td>
                <td class="num ${Fmt.isMissing(v.like_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.like_count))}</td>
                <td class="num ${Fmt.isMissing(v.comment_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.comment_count))}</td>
                <td class="num nowrap">${esc(Fmt.date(v.upload_date))}</td>
                <td class="num">${esc(Fmt.duration(v.duration))}</td>
                <td class="num">${esc(Fmt.compact(v.views_per_day))}</td>
              </tr>`).join('')}</tbody></table></div>`
          : UI.emptyState('▤', 'No ranking data', `No videos have a value for that metric.`);
      };
      topSelect.addEventListener('change', paintTop);
      paintTop();

      // --- full table ---
      const area = el.querySelector('#videoTableArea');
      const countEl = el.querySelector('#videoCount');
      const searchEl = el.querySelector('#videoSearch');
      const filterEl = el.querySelector('#videoFilter');
      const sizeEl = el.querySelector('#pageSize');

      const applyFilter = () => {
        const q = tableState.search.toLowerCase();
        let list = videos.filter((v) => !q || (v.title || '').toLowerCase().includes(q));
        if (tableState.filter === 'long') list = list.filter((v) => !v.is_short);
        if (tableState.filter === 'short') list = list.filter((v) => v.is_short);
        if (tableState.filter === 'recent') {
          const cutoff = Date.now() / 1000 - 30 * 86400;
          list = list.filter((v) => v.timestamp && v.timestamp >= cutoff);
        }
        if (tableState.filter === 'top') {
          const withViews = list.filter((v) => typeof v.view_count === 'number')
            .sort((a, b) => b.view_count - a.view_count);
          list = withViews.slice(0, Math.max(1, Math.ceil(withViews.length * 0.25)));
        }
        return list;
      };

      const paintTable = () => {
        const filtered = applyFilter();
        const sorted = UI.sortVideos(filtered, tableState.sortKey, tableState.sortDir);
        const start = (tableState.page - 1) * tableState.pageSize;
        const pageItems = sorted.slice(start, start + tableState.pageSize);
        area.innerHTML = UI.videoTable(pageItems, tableState) +
          UI.pagination(filtered.length, tableState.page, tableState.pageSize);
        countEl.textContent = `${filtered.length} of ${videos.length} videos`;

        area.querySelectorAll('th[data-sort]').forEach((th) => {
          th.addEventListener('click', () => {
            const key = th.dataset.sort;
            if (tableState.sortKey === key) {
              tableState.sortDir = tableState.sortDir === 'desc' ? 'asc' : 'desc';
            } else { tableState.sortKey = key; tableState.sortDir = 'desc'; }
            tableState.page = 1;
            paintTable();
          });
        });
        area.querySelectorAll('[data-page]').forEach((btn) => {
          btn.addEventListener('click', () => {
            const pages = Math.ceil(filtered.length / tableState.pageSize);
            tableState.page = btn.dataset.page === 'next'
              ? Math.min(pages, tableState.page + 1) : Math.max(1, tableState.page - 1);
            paintTable();
            area.scrollIntoView({ behavior: 'smooth', block: 'start' });
          });
        });
        area.querySelectorAll('[data-video-open]').forEach((link) => {
          link.addEventListener('click', () => global.App.go('video',
            { videoId: link.dataset.videoOpen, competitorId: c.id }));
        });
      };

      let searchTimer;
      searchEl.addEventListener('input', () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
          tableState.search = searchEl.value.trim();
          tableState.page = 1; paintTable();
        }, 200);
      });
      filterEl.addEventListener('change', () => {
        tableState.filter = filterEl.value; tableState.page = 1; paintTable();
      });
      sizeEl.addEventListener('change', () => {
        tableState.pageSize = Number(sizeEl.value); tableState.page = 1; paintTable();
      });
      paintTable();
    }
  };

  /* ================================================================== */
  /* VIDEO DETAIL                                                        */
  /* ================================================================== */
  Views.video = {
    title: 'Video',
    subtitle: '',
    async render(el, params) {
      el.innerHTML = UI.loading('Loading video…');
      let data;
      try { data = await API.video(params.videoId, params.competitorId); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const { video: v, competitor, metrics, title_analysis: ta } = data;
      global.App.setTitle(Fmt.truncate(v.title || 'Video', 68), v.channel_name || '');

      el.innerHTML = `
        <div class="breadcrumb">
          ${competitor ? `<button data-nav="competitors">Competitors</button><span>›</span>
            <button data-competitor="${competitor.id}">${esc(competitor.display_name)}</button><span>›</span>` : ''}
          <span>Video</span>
        </div>

        <div class="card video-hero" style="margin-bottom:20px">
          <div>${UI.thumbnail(v.thumbnail_url, v.video_id, '')
            .replace('class="thumb "', 'style="width:100%;aspect-ratio:16/9;border-radius:14px;object-fit:cover;border:1px solid var(--border)"')}</div>
          <div>
            <div class="video-title">${esc(v.title || 'Untitled')}</div>
            <div class="tag-row" style="margin-top:11px">
              ${v.is_short ? '<span class="badge badge-warn">Short</span>' : '<span class="badge">Long-form</span>'}
              ${v.live_status && v.live_status !== 'not_live' ? `<span class="badge">${esc(v.live_status)}</span>` : ''}
              ${(v.categories || []).map((cat) => `<span class="badge">${esc(cat)}</span>`).join('')}
              ${v.detail_level === 'flat' ? '<span class="badge badge-warn">Partial data</span>' : ''}
            </div>
            <div class="meta-list">
              <div class="meta-row"><div class="meta-key">Channel</div><div class="meta-val">${esc(v.channel_name || Fmt.NA)}</div></div>
              <div class="meta-row"><div class="meta-key">Video ID</div><div class="meta-val mono">${esc(v.video_id || Fmt.NA)}</div></div>
              <div class="meta-row"><div class="meta-key">URL</div><div class="meta-val">
                ${v.url ? `<a href="${esc(v.url)}" target="_blank" rel="noopener" class="mono">${esc(v.url)}</a>` : Fmt.NA}</div></div>
              <div class="meta-row"><div class="meta-key">Upload date</div><div class="meta-val">
                ${esc(Fmt.date(v.upload_date))} <span class="dim">${esc(Fmt.relative(v.upload_date))}</span></div></div>
              <div class="meta-row"><div class="meta-key">Duration</div><div class="meta-val">${esc(Fmt.duration(v.duration))}</div></div>
            </div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Video statistics</div>
            <div class="section-sub">Collected values come straight from YouTube</div></div></div>
          <div class="grid grid-4">
            <div class="stat"><div class="stat-label">Views ${UI.qualityPill(Fmt.isMissing(v.view_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.view_count) ? 'na' : ''}">${esc(Fmt.num(v.view_count))}</div></div>
            <div class="stat"><div class="stat-label">Likes ${UI.qualityPill(Fmt.isMissing(v.like_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.like_count) ? 'na' : ''}">${esc(Fmt.num(v.like_count))}</div>
              ${Fmt.isMissing(v.like_count) ? '<div class="stat-foot">Not exposed for this video</div>' : ''}</div>
            <div class="stat"><div class="stat-label">Comments ${UI.qualityPill(Fmt.isMissing(v.comment_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.comment_count) ? 'na' : ''}">${esc(Fmt.num(v.comment_count))}</div>
              ${Fmt.isMissing(v.comment_count) ? '<div class="stat-foot">Comments may be disabled or hidden</div>' : ''}</div>
            <div class="stat"><div class="stat-label">Duration ${UI.qualityPill(Fmt.isMissing(v.duration) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.duration) ? 'na' : ''}">${esc(Fmt.duration(v.duration))}</div></div>
          </div>
          <div class="grid grid-5" style="margin-top:14px">
            ${UI.statCards(metrics, ['views_per_day', 'days_online', 'like_rate',
                                     'comment_rate', 'engagement_rate', 'views_per_subscriber'])}
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Title analysis</div>
            <div class="section-sub">${esc(ta.note || '')}</div></div></div>
          <div class="grid grid-2">
            <div class="card">
              <div class="card-title">Observed patterns</div>
              <div class="tag-row" style="margin-top:12px">
                ${ta.patterns?.length
                  ? ta.patterns.map((p) => `<span class="tag" title="Matched: ${esc((p.evidence || []).join(', '))}">${esc(p.label)}</span>`).join('')
                  : '<span class="dim">No patterns matched the rule set.</span>'}
              </div>
              ${ta.patterns?.length ? `<details class="tech"><summary>What matched</summary>
                <pre>${esc(ta.patterns.map((p) => `${p.label}: ${(p.evidence || []).join(', ')}`).join('\n'))}</pre>
              </details>` : ''}
            </div>
            <div class="card">
              <div class="card-title">Title structure</div>
              <div class="meta-list" style="margin-top:8px">
                ${Object.entries(ta.stats || {}).map(([k, val]) => `
                  <div class="meta-row"><div class="meta-key">${esc(k.replace(/_/g, ' '))}</div>
                  <div class="meta-val">${esc(typeof val === 'boolean' ? (val ? 'Yes' : 'No') : String(val))}</div></div>`).join('')}
              </div>
            </div>
          </div>
        </div>

        ${(v.tags || []).length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">Tags</div>
            <div class="section-sub">${(v.tags || []).length} tags published with this video</div></div></div>
          <div class="card"><div class="tag-row">
            ${v.tags.map((t) => `<span class="tag tag-plain">${esc(t)}</span>`).join('')}</div></div>
        </div>` : `<div class="section"><div class="card">
            <div class="card-title">Tags</div>
            <p class="note" style="margin-top:8px">N/A — no tags were returned for this video.</p></div></div>`}

        <div class="section">
          <div class="section-head"><div><div class="section-title">Description</div></div></div>
          <div class="card">${v.description
            ? `<div class="desc-box">${esc(v.description)}</div>`
            : '<p class="note">N/A — no description available.</p>'}</div>
        </div>`;
    }
  };

  /* ================================================================== */
  /* COMPARE                                                             */
  /* ================================================================== */
  const compareState = { selected: new Set() };

  Views.compare = {
    title: 'Compare',
    subtitle: 'Select competitors to compare side by side',
    async render(el) {
      el.innerHTML = UI.loading('Loading competitors…');
      let data;
      try { data = await API.competitors(); } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];
      if (competitors.length < 1) {
        el.innerHTML = UI.emptyState('⇄', 'Nothing to compare yet',
          'Analyze at least two channels to unlock comparison.',
          `<button class="btn btn-primary" data-nav="add">Add Competitor</button>`);
        return;
      }
      compareState.selected = new Set(
        [...compareState.selected].filter((id) => competitors.some((c) => c.id === id)));
      if (!compareState.selected.size) {
        competitors.slice(0, Math.min(4, competitors.length))
          .forEach((c) => compareState.selected.add(c.id));
      }

      el.innerHTML = `
        <div class="card" style="margin-bottom:20px">
          <div class="card-head"><div><div class="card-title">Choose competitors</div>
            <div class="card-sub">Pick two or more for the fullest comparison</div></div>
            <div style="display:flex;gap:8px">
              <button class="btn btn-sm" id="selectAll">Select all</button>
              <button class="btn btn-sm" id="clearAll">Clear</button>
            </div></div>
          <div class="grid grid-4" id="pickers">
            ${competitors.map((c) => `
              <label class="checkbox-row ${compareState.selected.has(c.id) ? 'checked' : ''}"
                data-pick="${c.id}">
                <input type="checkbox" ${compareState.selected.has(c.id) ? 'checked' : ''} />
                <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                  ${esc(c.display_name)}</span>
              </label>`).join('')}
          </div>
        </div>
        <div id="compareResult"></div>`;

      const result = el.querySelector('#compareResult');
      const paint = async () => {
        const ids = [...compareState.selected];
        if (!ids.length) {
          result.innerHTML = UI.emptyState('⇄', 'No competitors selected',
            'Tick at least one competitor above.');
          return;
        }
        result.innerHTML = UI.loading('Building comparison…');
        try {
          result.innerHTML = renderComparison(await API.compare(ids));
        } catch (err) { result.innerHTML = UI.errorPanel(err); }
      };

      el.querySelectorAll('[data-pick]').forEach((row) => {
        row.addEventListener('change', () => {
          const id = Number(row.dataset.pick);
          const box = row.querySelector('input');
          if (box.checked) compareState.selected.add(id); else compareState.selected.delete(id);
          row.classList.toggle('checked', box.checked);
          paint();
        });
      });
      el.querySelector('#selectAll').addEventListener('click', () => {
        competitors.forEach((c) => compareState.selected.add(c.id));
        el.querySelectorAll('[data-pick]').forEach((r) => {
          r.querySelector('input').checked = true; r.classList.add('checked');
        });
        paint();
      });
      el.querySelector('#clearAll').addEventListener('click', () => {
        compareState.selected.clear();
        el.querySelectorAll('[data-pick]').forEach((r) => {
          r.querySelector('input').checked = false; r.classList.remove('checked');
        });
        paint();
      });
      paint();
    }
  };

  const COMPARE_ROWS = [
    ['subscriber_count', 'Subscribers', 'collected'],
    ['total_views', 'Total channel views', 'collected'],
    ['video_count', 'Total videos', 'collected'],
    ['sample_size', 'Videos analyzed', 'calculated'],
    ['avg_views', 'Average views', 'calculated'],
    ['median_views', 'Median views', 'calculated'],
    ['max_views', 'Best video', 'calculated'],
    ['avg_views_per_day', 'Average views/day', 'calculated'],
    ['videos_per_month', 'Videos per month', 'calculated'],
    ['upload_frequency_days', 'Days between uploads', 'calculated'],
    ['avg_duration', 'Average duration', 'calculated'],
    ['shorts_ratio', 'Shorts share', 'calculated'],
    ['engagement_rate', 'Engagement rate', 'calculated'],
    ['views_per_subscriber', 'Views per subscriber', 'calculated'],
    ['trend', 'Recent trend', 'calculated']
  ];

  function renderComparison(cmp) {
    const rows = cmp.competitors || [];
    if (!rows.length) return UI.emptyState('⇄', 'Nothing selected', 'Pick competitors above.');
    const currency = cmp.currency;
    const metricRows = COMPARE_ROWS.concat(
      cmp.revenue_mode ? [['est_monthly_revenue', 'Est. monthly revenue', 'estimated']] : []);

    const table = `<div class="table-wrap"><table>
      <thead><tr><th style="min-width:180px">Metric</th>
        ${rows.map((r) => `<th class="num">
          <div style="display:flex;align-items:center;gap:8px;justify-content:flex-end">
            ${UI.avatar(r.avatar_url, r.display_name, '').replace('class="avatar ', 'style="width:22px;height:22px" class="avatar ')}
            <span>${esc(Fmt.truncate(r.display_name, 20))}</span></div></th>`).join('')}
      </tr></thead><tbody>
      ${metricRows.map(([key, label, quality]) => {
        const best = cmp.best[key];
        return `<tr><td>${esc(label)} ${UI.qualityPill(quality)}</td>
          ${rows.map((r) => {
            const value = r.metrics[key];
            const isBest = best && best.competitor_id === r.id && rows.length > 1;
            return `<td class="num ${Fmt.isMissing(value) ? 'cell-na' : ''}"
              ${isBest ? 'style="color:var(--good);font-weight:650"' : ''}>
              ${esc(Fmt.metric(key, value, currency))}${isBest ? ' ★' : ''}</td>`;
          }).join('')}</tr>`;
      }).join('')}
      </tbody></table></div>
      <p class="note" style="margin-top:10px">★ marks the strongest value for that metric among
        the selected competitors. Blank cells mean the value was not available - they are not zero.</p>`;

    const chartData = (key) => rows.map((r, i) => ({
      label: r.display_name, value: r.metrics[key], color: Charts.PALETTE[i % Charts.PALETTE.length]
    }));

    const charts = `<div class="grid grid-2" style="margin-top:20px">
      <div class="card chart-card"><div class="card-title">Average views</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('avg_views'))}</div></div>
      <div class="card chart-card"><div class="card-title">Median views</div>
        <div class="card-sub">Less distorted by one viral video than the average</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('median_views'))}</div></div>
      <div class="card chart-card"><div class="card-title">Upload frequency</div>
        <div class="card-sub">Videos per month, derived from the analyzed sample</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('videos_per_month'),
          { format: (v) => v.toFixed(1) })}</div></div>
      <div class="card chart-card"><div class="card-title">Average views per day</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('avg_views_per_day'))}</div></div>
      <div class="card chart-card"><div class="card-title">Shorts vs long-form</div>
        <div style="margin-top:14px">${Charts.stackedRatio(rows.map((r) => ({
          label: r.display_name,
          shorts: (r.video_sample || []).filter((v) => v.is_short).length,
          long: (r.video_sample || []).filter((v) => !v.is_short).length
        })))}</div></div>
      <div class="card chart-card"><div class="card-title">Video performance distribution</div>
        <div class="card-sub">Views per video across every analyzed upload</div>
        <div style="margin-top:14px">${Charts.groupedColumns(
          rows.map((r) => r.display_name),
          [{ name: 'Best', color: Charts.PALETTE[0],
             values: rows.map((r) => r.metrics.max_views ?? null) },
           { name: 'Median', color: Charts.PALETTE[2],
             values: rows.map((r) => r.metrics.median_views ?? null) },
           { name: 'Worst', color: Charts.PALETTE[3],
             values: rows.map((r) => r.metrics.min_views ?? null) }])}</div></div>
    </div>`;

    return `<div class="section">
      <div class="section-head"><div><div class="section-title">Side-by-side metrics</div>
        <div class="section-sub">Every value is either collected from YouTube or calculated
          from the collected sample</div></div>
        <button class="btn btn-sm" data-export-selected="${rows.map((r) => r.id).join(',')}">Export these</button>
      </div>${table}</div>${charts}`;
  }

  /* ================================================================== */
  /* LEADERBOARD                                                         */
  /* ================================================================== */
  Views.leaderboard = {
    title: 'Leaderboard',
    subtitle: 'Rank your saved competitors by any metric',
    async render(el, params) {
      const sortKey = params?.sort || 'avg_views';
      el.innerHTML = UI.loading('Building leaderboard…');
      let data;
      try { data = await API.leaderboard(sortKey); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const rows = data.rows || [];
      if (!rows.length) {
        el.innerHTML = UI.emptyState('▲', 'No competitors yet',
          'Analyze channels first and they will be ranked here.',
          `<button class="btn btn-primary" data-nav="add">Add Competitor</button>`);
        return;
      }
      const defs = data.metric_definitions || {};
      const available = Object.entries(defs).filter(([k]) =>
        k !== 'est_monthly_revenue' || data.revenue_mode);

      el.innerHTML = `
        <div class="toolbar">
          <label class="note">Rank by</label>
          <select class="input" id="lbSort">
            ${available.map(([k, d]) => `<option value="${k}" ${k === data.sort_key ? 'selected' : ''}>
              ${esc(d.label)}</option>`).join('')}
          </select>
          <div class="spacer"></div>
          <span class="note">${esc(data.note)}</span>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Metric leaders</div>
            <div class="section-sub">Strongest competitor for each metric, judged independently</div></div></div>
          <div class="grid grid-4">
            ${Object.entries(data.leaders).map(([key, l]) => `
              <div class="stat" style="cursor:pointer" data-lb-sort="${esc(key)}">
                <div class="stat-label">${esc(l.label)}</div>
                <div class="stat-value" style="font-size:16px">${esc(Fmt.truncate(l.display_name, 20))}</div>
                <div class="stat-foot">${esc(Fmt.metric(key, l.value, data.currency))}</div>
              </div>`).join('')}
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Full ranking</div>
            <div class="section-sub">Ordered by ${esc(defs[data.sort_key]?.label || data.sort_key)}
              ${defs[data.sort_key]?.higher_is_better ? '(higher is better)' : '(lower is better)'}</div></div></div>
          <div class="table-wrap"><table>
            <thead><tr><th style="width:52px">#</th><th>Competitor</th>
              <th class="num">Subs</th><th class="num">Avg views</th><th class="num">Median</th>
              <th class="num">Views/day</th><th class="num">Videos/mo</th>
              <th class="num">Engagement</th>
              ${data.revenue_mode ? '<th class="num">Est. monthly revenue</th>' : ''}
            </tr></thead><tbody>
            ${rows.map((r) => {
              const m = r.metrics;
              const medal = r.rank === 1 ? '🥇' : r.rank === 2 ? '🥈' : r.rank === 3 ? '🥉' : (r.rank ?? '–');
              return `<tr><td>${medal}</td>
                <td><div style="display:flex;align-items:center;gap:9px">
                  ${UI.avatar(r.avatar_url, r.display_name, '').replace('class="avatar ', 'style="width:26px;height:26px;font-size:11px" class="avatar ')}
                  <span class="title-link" data-competitor="${r.id}">${esc(r.display_name)}</span></div></td>
                <td class="num ${Fmt.isMissing(m.subscriber_count) ? 'cell-na' : ''}">${esc(Fmt.compact(m.subscriber_count))}</td>
                <td class="num ${Fmt.isMissing(m.avg_views) ? 'cell-na' : ''}">${esc(Fmt.compact(m.avg_views))}</td>
                <td class="num ${Fmt.isMissing(m.median_views) ? 'cell-na' : ''}">${esc(Fmt.compact(m.median_views))}</td>
                <td class="num ${Fmt.isMissing(m.avg_views_per_day) ? 'cell-na' : ''}">${esc(Fmt.compact(m.avg_views_per_day))}</td>
                <td class="num ${Fmt.isMissing(m.videos_per_month) ? 'cell-na' : ''}">${esc(Fmt.compact(m.videos_per_month))}</td>
                <td class="num ${Fmt.isMissing(m.engagement_rate) ? 'cell-na' : ''}">${esc(Fmt.percent(m.engagement_rate, 2))}</td>
                ${data.revenue_mode ? `<td class="num ${Fmt.isMissing(m.est_monthly_revenue) ? 'cell-na' : ''}">
                  ${esc(Fmt.money(m.est_monthly_revenue, data.currency))}</td>` : ''}
              </tr>`;
            }).join('')}
          </tbody></table></div>
        </div>`;

      el.querySelector('#lbSort').addEventListener('change', (e) =>
        global.App.go('leaderboard', { sort: e.target.value }));
      el.querySelectorAll('[data-lb-sort]').forEach((card) =>
        card.addEventListener('click', () =>
          global.App.go('leaderboard', { sort: card.dataset.lbSort })));
    }
  };

  /* ================================================================== */
  /* EXPORT                                                              */
  /* ================================================================== */
  Views.export = {
    title: 'Export',
    subtitle: 'Save your collected data as CSV or JSON',
    async render(el) {
      el.innerHTML = UI.loading('Loading…');
      let data, exportsList;
      try {
        [data, exportsList] = await Promise.all([API.competitors(), API.exports()]);
      } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];

      el.innerHTML = `
        <div class="grid grid-2" style="margin-bottom:22px">
          <div class="card">
            <div class="card-title">Structured JSON</div>
            <p class="note" style="margin:8px 0 16px">Complete dataset: channel facts, every
              collected video, all calculated metrics with their quality flags, title patterns
              and revenue estimates. Best format for deeper analysis elsewhere.</p>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn btn-primary" data-download="/api/export/json">Export JSON (all)</button>
              <button class="btn" data-download="/api/export/json?download=false" data-preview="1">Preview</button>
            </div>
          </div>
          <div class="card">
            <div class="card-title">Human-readable CSV</div>
            <p class="note" style="margin:8px 0 16px">Spreadsheet-friendly. The video export has
              one row per video; the summary export has one row per competitor. Opens directly
              in Excel with correct accents.</p>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn btn-primary" data-download="/api/export/csv?kind=videos">Export videos CSV</button>
              <button class="btn" data-download="/api/export/csv?kind=summary">Export summary CSV</button>
            </div>
          </div>
        </div>

        ${competitors.length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">Export selected competitors</div>
            <div class="section-sub">Leave everything unticked to export all</div></div></div>
          <div class="card">
            <div class="grid grid-4" style="margin-bottom:16px">
              ${competitors.map((c) => `
                <label class="checkbox-row" data-exp="${c.id}">
                  <input type="checkbox" />
                  <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                    ${esc(c.display_name)}</span></label>`).join('')}
            </div>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn" id="expJson">Export selected as JSON</button>
              <button class="btn" id="expCsv">Export selected as CSV</button>
              <button class="btn btn-ghost" id="openFolder">Open exports folder</button>
            </div>
          </div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">Saved export files</div>
            <div class="section-sub mono">${esc(exportsList.folder)}</div></div></div>
          ${(exportsList.exports || []).length ? `<div class="table-wrap"><table>
            <thead><tr><th>File</th><th>Type</th><th class="num">Size</th><th class="num">Created</th><th></th></tr></thead>
            <tbody>${exportsList.exports.map((f) => `<tr>
              <td class="mono">${esc(f.name)}</td>
              <td><span class="badge">${esc(f.kind.toUpperCase())}</span></td>
              <td class="num">${esc(Fmt.bytes(f.size_bytes))}</td>
              <td class="num nowrap">${esc(Fmt.relative(f.modified))}</td>
              <td class="num"><a class="btn btn-sm" href="/api/exports/${encodeURIComponent(f.name)}"
                download>Download</a></td></tr>`).join('')}</tbody></table></div>`
            : UI.emptyState('⤓', 'No exports yet', 'Exported files will be listed here and saved in the exports folder.')}
        </div>`;

      const selectedIds = () => [...el.querySelectorAll('[data-exp] input:checked')]
        .map((box) => box.closest('[data-exp]').dataset.exp);

      el.querySelectorAll('[data-exp]').forEach((row) =>
        row.addEventListener('change', () =>
          row.classList.toggle('checked', row.querySelector('input').checked)));

      el.querySelectorAll('[data-download]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const url = btn.dataset.download;
          if (btn.dataset.preview) {
            try {
              const payload = await fetch(url).then((r) => r.json());
              UI.openModal({
                title: 'JSON preview',
                body: `<pre style="max-height:52vh;overflow:auto;font-size:11px;font-family:var(--mono)">${
                  esc(JSON.stringify(payload, null, 2).slice(0, 20000))}</pre>`,
                buttons: [{ label: 'Close', class: 'btn-ghost' }]
              });
            } catch (e) { UI.toast('bad', 'Preview failed', String(e)); }
            return;
          }
          triggerDownload(url);
        });
      });

      el.querySelector('#expJson')?.addEventListener('click', () => {
        const ids = selectedIds();
        triggerDownload('/api/export/json' + (ids.length ? `?ids=${ids.join(',')}` : ''));
      });
      el.querySelector('#expCsv')?.addEventListener('click', () => {
        const ids = selectedIds();
        triggerDownload('/api/export/csv?kind=videos' + (ids.length ? `&ids=${ids.join(',')}` : ''));
      });
      el.querySelector('#openFolder')?.addEventListener('click', async () => {
        try {
          const res = await API.openExportFolder();
          UI.toast(res.opened ? 'good' : 'info',
            res.opened ? 'Folder opened' : 'Exports folder', res.folder);
        } catch (e) { UI.toast('bad', 'Could not open folder', ''); }
      });
    }
  };

  function triggerDownload(url) {
    const a = document.createElement('a');
    a.href = url;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    a.remove();
    UI.toast('good', 'Export started', 'The file is also saved in your exports folder.');
  }

  /* ================================================================== */
  /* SETTINGS + SYSTEM STATUS                                            */
  /* ================================================================== */
  Views.settings = {
    title: 'Settings & System Status',
    subtitle: 'Local tools, extraction options and revenue assumptions',
    async render(el) {
      el.innerHTML = UI.loading('Checking your system…');
      let status, settings, logs;
      try {
        [status, settings, logs] = await Promise.all([API.status(), API.getSettings(), API.logs(12)]);
      } catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const icon = { ready: '✅', warning: '⚠️', missing: '❌' };
      el.innerHTML = `
        <div class="section">
          <div class="section-head"><div><div class="section-title">System status</div>
            <div class="section-sub">Detected only — this app never installs or updates anything</div></div>
            <button class="btn btn-sm" id="recheck">Re-check</button></div>
          <div class="card">
            ${status.checks.map((c) => `
              <div class="status-row">
                <div class="status-icon">${icon[c.status] || '•'}</div>
                <div style="flex:1">
                  <div class="status-name">${esc(c.name)}
                    ${c.required ? '' : '<span class="badge" style="font-size:10px;padding:1px 7px">optional</span>'}</div>
                  <div class="status-detail">${esc(c.detail)}</div>
                  ${c.path ? `<div class="status-detail mono">${esc(Fmt.truncate(c.path, 84))}</div>` : ''}
                </div>
                <div class="status-version">${esc(c.version || 'not found')}</div>
              </div>`).join('')}
          </div>
          <div class="grid grid-4" style="margin-top:14px">
            <div class="stat"><div class="stat-label">Platform</div>
              <div class="stat-value" style="font-size:15px">${esc(status.app.platform)}</div></div>
            <div class="stat"><div class="stat-label">Competitors stored</div>
              <div class="stat-value">${status.database.competitors}</div></div>
            <div class="stat"><div class="stat-label">Videos stored</div>
              <div class="stat-value">${status.database.videos}</div></div>
            <div class="stat"><div class="stat-label">Database size</div>
              <div class="stat-value" style="font-size:17px">${esc(Fmt.bytes(status.app.database_size_bytes))}</div>
              <div class="stat-foot mono">${esc(Fmt.truncate(status.app.database_path, 40))}</div></div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Extraction settings</div>
            <div class="section-sub">Higher limits collect more data but take longer and increase
              the chance YouTube rate-limits you</div></div></div>
          <div class="card">
            ${settingRow('Videos per channel', 'How many recent uploads to collect (1–200).',
              `<input type="number" class="input" id="set_max_videos" min="1" max="200" value="${settings.max_videos}">`)}
            ${settingRow('Collect full video details',
              'Fetches each video individually so likes, comments, tags and exact dates are available. Turning this off is much faster but leaves those fields as N/A.',
              switchHtml('set_deep_fetch', settings.deep_fetch))}
            ${settingRow('Parallel workers', 'Simultaneous yt-dlp requests during detail collection (1–8).',
              `<input type="number" class="input" id="set_deep_workers" min="1" max="8" value="${settings.deep_workers}">`)}
            ${settingRow('Scan the Shorts tab',
              'Improves Shorts vs long-form accuracy by confirming which videos YouTube lists as Shorts.',
              switchHtml('set_include_shorts_tab', settings.include_shorts_tab))}
            ${settingRow('Network timeout', 'Seconds before a single request gives up.',
              `<input type="number" class="input" id="set_socket_timeout" min="5" max="180" value="${settings.socket_timeout}">`)}
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Revenue mode</div>
            <div class="section-sub">Estimates only, from an RPM you supply. Never official
              YouTube earnings.</div></div></div>
          <div class="card">
            ${settingRow('Enable revenue estimates', 'Shows estimated monthly revenue across the app.',
              switchHtml('set_revenue_mode', settings.revenue_mode))}
            ${settingRow('Global RPM', 'Estimated revenue per 1,000 views, in USD. Individual competitors can override this.',
              `<input type="number" step="0.1" min="0" class="input" id="set_global_rpm" value="${settings.global_rpm}">`)}
            ${settingRow('Currency code', 'Display currency label, e.g. USD, EUR, IRR.',
              `<input type="text" class="input" id="set_currency_code" maxlength="6" value="${esc(settings.currency_code)}">`)}
            ${settingRow('Currency rate', 'How many units of your currency equal 1 USD. Set manually — no live rate is fetched.',
              `<input type="number" step="0.0001" min="0" class="input" id="set_currency_rate" value="${settings.currency_rate}">`)}
          </div>
        </div>

        <div style="display:flex;gap:9px;margin-bottom:26px">
          <button class="btn btn-primary" id="saveSettings">Save settings</button>
          <span class="note" id="saveHint" style="align-self:center"></span>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">Recent extraction log</div>
            <div class="section-sub">Local troubleshooting history</div></div></div>
          ${(logs.logs || []).length ? `<div class="table-wrap"><table>
            <thead><tr><th class="num" style="width:110px">When</th><th style="width:78px">Type</th>
              <th style="width:82px">Result</th><th>Message</th></tr></thead>
            <tbody>${logs.logs.map((l) => `<tr>
              <td class="num nowrap dim">${esc(Fmt.relative(l.created_at))}</td>
              <td><span class="badge">${esc(l.kind || '—')}</span></td>
              <td><span class="badge ${l.status === 'success' ? 'badge-good' : 'badge-bad'}">${esc(l.status)}</span></td>
              <td>${esc(Fmt.truncate(l.message, 96))}
                ${l.technical ? `<details class="tech"><summary>Technical details</summary>
                  <pre>${esc(l.technical)}</pre></details>` : ''}</td>
            </tr>`).join('')}</tbody></table></div>`
            : UI.emptyState('▤', 'No extractions yet', 'Analysis attempts will be logged here.')}
        </div>

        <div class="alert alert-info" style="margin-bottom:20px">
          <div class="alert-icon">🔒</div><div>
            <div class="alert-title">Privacy</div>
            <div class="alert-body">All data stays on this computer in a local SQLite file.
              No account login, no cookies, no cloud service, no telemetry. Only outbound traffic
              is yt-dlp reading public YouTube pages.</div>
          </div>
        </div>`;

      el.querySelector('#recheck').addEventListener('click', () => Views.settings.render(el));
      el.querySelector('#saveSettings').addEventListener('click', async () => {
        const payload = {
          max_videos: Number(el.querySelector('#set_max_videos').value),
          deep_fetch: el.querySelector('#set_deep_fetch').checked,
          deep_workers: Number(el.querySelector('#set_deep_workers').value),
          include_shorts_tab: el.querySelector('#set_include_shorts_tab').checked,
          socket_timeout: Number(el.querySelector('#set_socket_timeout').value),
          revenue_mode: el.querySelector('#set_revenue_mode').checked,
          global_rpm: Number(el.querySelector('#set_global_rpm').value),
          currency_code: el.querySelector('#set_currency_code').value,
          currency_rate: Number(el.querySelector('#set_currency_rate').value)
        };
        try {
          await API.saveSettings(payload);
          UI.toast('good', 'Settings saved', 'They apply to your next analysis.');
          el.querySelector('#saveHint').textContent = 'Saved.';
        } catch (err) { UI.toast('bad', 'Could not save', err.message); }
      });
    }
  };

  function settingRow(label, description, control) {
    return `<div class="setting-row">
      <div><div class="setting-label">${esc(label)}</div>
        <div class="setting-desc">${esc(description)}</div></div>
      <div class="setting-control">${control}</div></div>`;
  }

  function switchHtml(id, checked) {
    return `<label class="switch"><input type="checkbox" id="${id}" ${checked ? 'checked' : ''}>
      <span class="slider"></span></label>`;
  }

  global.Views = Views;
})(window);
