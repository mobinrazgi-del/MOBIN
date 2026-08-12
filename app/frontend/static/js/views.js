/* رندرکننده صفحه‌ها. هر نما تابع render(container, params) دارد و می‌تواند
   رویدادهای خودش را ثبت کند. همه داده‌ها از API محلی می‌آیند - هیچ داده ساختگی‌ای نیست. */
(function (global) {
  'use strict';

  const esc = (t) => Fmt.esc(t);
  const Views = {};

  /** برچسب فارسی نوع نشانی که از سرور می‌آید. */
  const KIND_LABELS = { channel: 'کانال', video: 'ویدیو', playlist: 'پلی‌لیست', unknown: 'ناشناخته' };

  /** برچسب فارسی وضعیت پخش زنده. */
  const LIVE_LABELS = {
    is_live: 'در حال پخش زنده', was_live: 'پخش زنده بوده',
    is_upcoming: 'پخش زنده آینده', post_live: 'تازه پایان‌یافته', not_live: 'غیرزنده'
  };

  /** برچسب فارسی آمار ساختاری عنوان. */
  const TITLE_STAT_LABELS = {
    character_count: 'تعداد نویسه', word_count: 'تعداد کلمه', number_count: 'تعداد عدد',
    uppercase_words: 'کلمات با حروف بزرگ', emoji_count: 'تعداد ایموجی',
    is_question: 'پرسشی است', has_brackets: 'دارای پرانتز یا کروشه',
    has_pipe_or_dash: 'دارای خط تیره یا خط عمودی', avg_word_length: 'میانگین طول کلمه',
    length_band: 'بازه طول'
  };
  const LENGTH_BANDS = { short: 'کوتاه', medium: 'متوسط', long: 'بلند' };

  function formatTitleStat(key, value) {
    if (typeof value === 'boolean') return Fmt.bool(value);
    if (key === 'length_band') return LENGTH_BANDS[value] || value;
    if (typeof value === 'number') return Fmt.faDigits(String(value).replace('.', '٫'));
    return String(value);
  }

  /* ================================================================== */
  /* داشبورد                                                             */
  /* ================================================================== */
  Views.dashboard = {
    title: 'داشبورد',
    subtitle: 'داشبورد تحلیل محلی کانال‌ها و ویدیوهای یوتیوب',
    async render(el) {
      el.innerHTML = UI.loading('در حال بارگذاری داده‌های محلی شما…');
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
          ${UI.emptyState('◧', 'هنوز رقیبی تحلیل نشده است',
            'نشانی کانال یا ویدیوی یوتیوب را وارد کنید تا داده واقعی با yt-dlp جمع‌آوری شود. همه چیز روی همین رایانه ذخیره می‌شود.',
            `<button class="btn btn-primary btn-lg" data-nav="add">اولین رقیب خود را اضافه کنید</button>`)}
          ${howItWorks()}`;
        return;
      }

      // جمع‌بندی همه چیزهایی که به‌صورت محلی ذخیره شده‌اند.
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
            <div class="stat"><div class="stat-label">رقبای تحت پیگیری ${UI.qualityPill('calculated')}</div>
              <div class="stat-value">${Fmt.faDigits(totals.competitors)}</div>
              <div class="stat-foot">ذخیره‌شده در پایگاه داده محلی شما</div></div>
            <div class="stat"><div class="stat-label">ویدیوهای جمع‌آوری‌شده ${UI.qualityPill('collected')}</div>
              <div class="stat-value">${Fmt.num(totals.videos)}</div>
              <div class="stat-foot">در همه کانال‌های تحلیل‌شده</div></div>
            <div class="stat"><div class="stat-label">مجموع مشترکان ${UI.qualityPill('collected')}</div>
              <div class="stat-value ${totals.subs === null ? 'na' : ''}">${esc(Fmt.compact(totals.subs))}</div>
              <div class="stat-foot">فقط کانال‌هایی که این عدد را منتشر می‌کنند</div></div>
            <div class="stat"><div class="stat-label">مجموع بازدید کانال‌ها ${UI.qualityPill('collected')}</div>
              <div class="stat-value ${totals.views === null ? 'na' : ''}">${esc(Fmt.compact(totals.views))}</div>
              <div class="stat-foot">آمار کل عمر کانال، در جایی که منتشر شده</div></div>
          </div>
        </div>

        <div class="section">
          <div class="section-head">
            <div><div class="section-title">میانگین بازدید هر رقیب</div>
              <div class="section-sub">محاسبه‌شده از ویدیوهای اخیر جمع‌آوری‌شده برای هر کانال</div></div>
            <button class="btn btn-sm" data-nav="compare">مقایسه رقبا</button>
          </div>
          <div class="card chart-card">
            ${Charts.barChart(withAvg.map((x) => ({ label: x.c.display_name, value: x.v })),
              { emptyMessage: 'هنوز داده بازدیدی جمع‌آوری نشده است.' })}
          </div>
        </div>

        <div class="section">
          <div class="section-head">
            <div><div class="section-title">رقبای شما</div>
              <div class="section-sub">روی هر کارت کلیک کنید تا جزئیات کامل باز شود</div></div>
            <button class="btn btn-sm" data-nav="competitors">دیدن همه</button>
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
        <div class="alert-title">${esc(missing.map((m) => m.name).join('، '))} پیدا نشد</div>
        <div class="alert-body">تا وقتی این ابزار نصب نشود تحلیل انجام نمی‌شود.
          برای دیدن دستور دقیق، «وضعیت سیستم» را باز کنید.</div>
        <div style="margin-top:10px"><button class="btn btn-sm" data-nav="settings">باز کردن وضعیت سیستم</button></div>
        </div></div>`;
    }
    return '';
  }

  function howItWorks() {
    return `<div class="section" style="margin-top:22px">
      <div class="grid grid-3">
        <div class="card"><div class="card-title">۱ · نشانی را وارد کنید</div>
          <p class="note" style="margin:8px 0 0">هر کانال یوتیوب (<span class="mono">youtube.com/@name</span>)
          یا ویدیو (<span class="mono">watch?v=…</span>).</p></div>
        <div class="card"><div class="card-title">۲ · yt-dlp داده را جمع می‌کند</div>
          <p class="note" style="margin:8px 0 0">فقط فراداده عمومی. بدون ورود به حساب، بدون کوکی،
          و بدون ارسال چیزی به جایی.</p></div>
        <div class="card"><div class="card-title">۳ · بررسی و خروجی گرفتن</div>
          <p class="note" style="margin:8px 0 0">شاخص‌ها، بهترین ویدیوها، مقایسه‌ها و
          خروجی CSV/JSON — همه روی همین رایانه ذخیره می‌شوند.</p></div>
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
        ${c.is_verified ? '<span class="badge badge-accent" title="کانال تأییدشده">✓</span>' : ''}
      </div>
      <div class="comp-stats">
        <div class="mini-stat"><div class="mini-label">مشترکان</div>
          <div class="mini-value ${Fmt.isMissing(c.subscriber_count) ? 'na' : ''}">${esc(Fmt.compact(c.subscriber_count))}</div></div>
        <div class="mini-stat"><div class="mini-label">میانگین بازدید</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">ویدیو در ماه</div>
          <div class="mini-value ${Fmt.isMissing(m.videos_per_month) ? 'na' : ''}">${esc(Fmt.compact(m.videos_per_month))}</div></div>
      </div>
      ${rev.est_monthly_revenue !== undefined ? `<div class="note">
        درآمد ماهانه تخمینی: <strong>${esc(Fmt.money(rev.est_monthly_revenue, c.revenue.currency))}</strong>
        ${UI.qualityPill('estimated')}</div>` : ''}
      <div class="note">${Fmt.faDigits(c.stored_videos || 0)} ویدیوی تحلیل‌شده ·
        به‌روزرسانی ${esc(Fmt.relative(c.last_analyzed_at))}</div>
    </div>`;
  }

  /* ================================================================== */
  /* افزودن رقیب                                                         */
  /* ================================================================== */
  Views.add = {
    title: 'افزودن رقیب',
    subtitle: 'نشانی کانال یا ویدیوی یوتیوب را وارد کنید تا داده واقعی با yt-dlp جمع‌آوری شود',
    async render(el, params) {
      el.innerHTML = `
        <div class="hero">
          <h2>تحلیل یک کانال یا ویدیوی یوتیوب</h2>
          <p>هر نشانی عمومی یوتیوب را وارد کنید. برنامه به‌صورت محلی با yt-dlp فراداده عمومی را
             جمع می‌کند، شاخص‌ها را محاسبه می‌کند و نتیجه را در پایگاه داده محلی شما ذخیره می‌کند.</p>
          <div class="url-row">
            <input type="text" class="url-input" id="addUrl" spellcheck="false" autocomplete="off" dir="ltr"
              placeholder="نشانی ویدیو یا کانال یوتیوب را اینجا بچسبانید..." value="${esc(params?.url || '')}" />
          </div>
          <div class="analyze-actions">
            <button class="btn btn-primary btn-lg" id="analyzeChannel">
              <span class="btn-icon">▤</span> تحلیل کانال</button>
            <button class="btn btn-lg" id="analyzeVideo">
              <span class="btn-icon">▶</span> تحلیل ویدیو</button>
          </div>
          <div class="url-hints">
            <span>کانال: <code>youtube.com/@channelname</code></span>
            <span>ویدیو: <code>youtube.com/watch?v=VIDEOID</code></span>
            <span id="detectHint"></span>
          </div>
        </div>
        <div id="progressArea"></div>
        <div id="recentArea"></div>`;

      const input = el.querySelector('#addUrl');
      const channelBtn = el.querySelector('#analyzeChannel');
      const videoBtn = el.querySelector('#analyzeVideo');
      const hint = el.querySelector('#detectHint');

      /* دکمه‌ای که با نوع شناسایی‌شده نشانی می‌خواند برجسته می‌شود، اما هر دو
         دکمه همیشه فعال می‌مانند تا کاربر بتواند انتخاب خودش را تحمیل کند. */
      const highlight = (kind) => {
        const isChannel = kind === 'channel' || kind === 'playlist';
        const isVideo = kind === 'video';
        channelBtn.classList.toggle('btn-primary', isChannel || (!isVideo && !isChannel));
        videoBtn.classList.toggle('btn-primary', isVideo);
      };

      const detect = () => {
        const value = input.value.trim();
        if (!value) { hint.innerHTML = ''; return; }
        API.detect(value).then((parsed) => {
          const map = {
            channel: '<span class="badge badge-accent">کانال شناسایی شد</span>',
            video: '<span class="badge badge-accent">ویدیو شناسایی شد</span>',
            playlist: '<span class="badge badge-accent">پلی‌لیست شناسایی شد</span>',
            unknown: '<span class="badge badge-warn">این نشانی یوتیوب شناخته نشد</span>'
          };
          hint.innerHTML = map[parsed.kind] || '';
          highlight(parsed.kind);
        }).catch(() => { hint.innerHTML = ''; });
      };
      let debounce;
      input.addEventListener('input', () => {
        clearTimeout(debounce);
        debounce = setTimeout(detect, 320);
      });
      if (input.value) detect();

      const run = (kind) => Views.add.startAnalysis(input.value.trim(), el, kind);
      channelBtn.addEventListener('click', () => run('channel'));
      videoBtn.addEventListener('click', () => run('video'));
      // Enter نوع شناسایی‌شده را اجرا می‌کند تا جریان کار سریع بماند.
      input.addEventListener('keydown', (e) => { if (e.key === 'Enter') run(null); });
      input.focus();

      renderRecentJobs(el.querySelector('#recentArea'));
      if (params?.autostart && params.url) run();
    },

    async startAnalysis(url, el, kind) {
      const area = el.querySelector('#progressArea');
      const buttons = [el.querySelector('#analyzeChannel'), el.querySelector('#analyzeVideo')]
        .filter(Boolean);
      const labels = buttons.map((b) => b.innerHTML);
      const restore = () => buttons.forEach((b, i) => {
        b.disabled = false;
        b.innerHTML = labels[i];
      });
      if (!url) {
        UI.toast('bad', 'چیزی برای تحلیل نیست', 'ابتدا یک نشانی یوتیوب وارد کنید.');
        return;
      }
      const pressed = kind === 'video' ? buttons[1] : buttons[0];
      buttons.forEach((b) => { b.disabled = true; });
      if (pressed) pressed.innerHTML = '<span class="spinner"></span> در حال تحلیل';

      let job;
      try {
        job = await API.analyze(url, kind);
      } catch (err) {
        area.innerHTML = UI.errorPanel(err);
        restore();
        return;
      }

      const draw = (j) => {
        area.innerHTML = `<div class="card progress-panel">
          <div class="card-head">
            <div><div class="card-title">${j.status === 'running' ? 'در حال تحلیل…'
              : j.status === 'done' ? 'تحلیل کامل شد' : 'تحلیل ناموفق بود'}</div>
              <div class="card-sub mono">${esc(Fmt.truncate(j.url, 74))}</div></div>
            <span class="badge ${j.status === 'done' ? 'badge-good' : j.status === 'failed' ? 'badge-bad' : 'badge-accent'}">
              ${esc(KIND_LABELS[j.kind] || j.kind)}</span>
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
          UI.toast('bad', 'تحلیل ناموفق بود', finished.error?.message);
        } else {
          const r = finished.result || {};
          UI.toast('good', 'تحلیل کامل شد',
            r.kind === 'channel'
              ? `${r.channel?.channel_name || 'کانال'} · ${Fmt.faDigits(r.video_count)} ویدیو`
              : r.video?.title || 'ویدیو تحلیل شد');
          outcome.innerHTML = `<div style="margin-top:16px;display:flex;gap:9px;flex-wrap:wrap">
            ${r.kind === 'channel'
              ? `<button class="btn btn-primary" data-open-competitor="${r.competitor_id}">باز کردن داشبورد رقیب</button>`
              : `<button class="btn btn-primary" data-open-video="${esc(r.video_id)}"
                   data-competitor="${r.competitor_id || ''}">دیدن جزئیات ویدیو</button>`}
            <button class="btn" data-nav="competitors">دیدن همه رقبا</button>
            <button class="btn btn-ghost" data-analyze-another>تحلیل نشانی دیگر</button>
          </div>`;
          global.App.refreshCompetitorCount();
        }
      } catch (err) {
        area.innerHTML = UI.errorPanel(err);
      } finally {
        restore();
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
        <div class="section-head"><div><div class="section-title">تحلیل‌های اخیر</div>
          <div class="section-sub">در همین نشست</div></div></div>
        <div class="card"><div class="steps">${past.slice(0, 6).map((j) => `
          <div class="step ${j.status === 'done' ? 'done' : 'failed'}">
            <span class="step-icon">${j.status === 'done' ? '✓' : '✕'}</span>
            <span class="mono">${esc(Fmt.truncate(j.url, 62))}</span>
            <span class="step-detail">${j.status === 'done'
              ? esc(j.result?.channel?.channel_name || j.result?.video?.title || 'انجام شد')
              : esc(Fmt.truncate(j.error?.message || 'ناموفق', 40))}</span>
          </div>`).join('')}</div></div></div>`;
    } catch (e) { container.innerHTML = ''; }
  }

  /* ================================================================== */
  /* فهرست رقبا                                                          */
  /* ================================================================== */
  Views.competitors = {
    title: 'رقبا',
    subtitle: 'همه کانال‌هایی که تحلیل کرده‌اید، ذخیره‌شده روی همین رایانه',
    async render(el) {
      el.innerHTML = UI.loading('در حال بارگذاری رقبا…');
      let data;
      try { data = await API.competitors(); } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];
      if (!competitors.length) {
        el.innerHTML = UI.emptyState('☰', 'هیچ رقیبی ذخیره نشده است',
          'یک کانال یوتیوب را تحلیل کنید تا به‌صورت خودکار اینجا ذخیره شود.',
          `<button class="btn btn-primary" data-nav="add">افزودن رقیب</button>`);
        return;
      }
      el.innerHTML = `
        <div class="toolbar">
          <input class="search-input" id="compSearch" placeholder="جست‌وجوی رقبا…" />
          <select class="input" id="compSort">
            <option value="recent">تحلیل‌شده اخیر</option>
            <option value="name">نام (الفبایی)</option>
            <option value="subs">مشترکان</option>
            <option value="avg">میانگین بازدید</option>
          </select>
          <div class="spacer"></div>
          <button class="btn" data-nav="compare">مقایسه</button>
          <button class="btn btn-primary" data-nav="add">افزودن رقیب</button>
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
          if (key === 'name') return (a.display_name || '').localeCompare(b.display_name || '', Fmt.LOCALE);
          if (key === 'subs') return (b.subscriber_count || -1) - (a.subscriber_count || -1);
          if (key === 'avg') return ((b.metrics_summary || {}).avg_views || -1)
                                  - ((a.metrics_summary || {}).avg_views || -1);
          return String(b.last_analyzed_at || '').localeCompare(String(a.last_analyzed_at || ''));
        });
        grid.innerHTML = list.length
          ? list.map((c) => detailedCompetitorCard(c, data.settings)).join('')
          : UI.emptyState('◌', 'موردی پیدا نشد', 'هیچ رقیبی با این جست‌وجو مطابقت ندارد.');
      };
      search.addEventListener('input', paint);
      sort.addEventListener('change', paint);
      paint();
    }
  };

  /* ------------------------------------------------------------------ */
  /* بخش‌های گزارش رقابتی: ضعیف‌ترین‌ها، شورتز در برابر بلند، تناوب انتشار */
  /* ------------------------------------------------------------------ */

  /** یک سطر فشرده ویدیو برای فهرست‌های برترین/ضعیف‌ترین. */
  function highlightRow(v, rank, tone) {
    return `<div class="hl-row" data-video-open="${esc(v.video_id)}" style="cursor:pointer">
      <span class="hl-rank ${tone}">${Fmt.faDigits(rank)}</span>
      <img class="hl-thumb" src="${esc(v.thumbnail_url || '')}" alt="" loading="lazy"
           onerror="this.style.visibility='hidden'" />
      <span class="hl-title" title="${esc(v.title || '')}">${esc(Fmt.truncate(v.title, 70))}</span>
      ${v.is_short ? '<span class="badge badge-warn">شورتز</span>' : ''}
      <span class="hl-views">${esc(Fmt.metric('view_count', v.view_count))}</span>
      <span class="hl-date dim">${esc(Fmt.date(v.upload_date))}</span>
    </div>`;
  }

  function renderWorstVideos(h) {
    if (!h?.worst?.length) return '';
    return `<div class="section">
      <div class="section-head"><div><div class="section-title">کم‌بازده‌ترین ویدیوها</div>
        <div class="section-sub">کمترین بازدید در نمونه تحلیل‌شده. ویدیوهای تازه‌منتشرشده
          طبیعتاً پایین‌ترند — این فهرست را در کنار تاریخ انتشار بخوانید.</div></div></div>
      <div class="card">${h.worst.map((v, i) => highlightRow(v, i + 1, 'bad')).join('')}</div>
    </div>`;
  }

  function renderShortsVsLong(h, summary) {
    const s = h?.shorts_vs_long;
    if (!s || (!s.shorts_count && !s.longform_count)) return '';
    const total = s.shorts_count + s.longform_count;
    const shortsPct = total ? (s.shorts_count / total) * 100 : 0;
    // برنده فقط وقتی اعلام می‌شود که هر دو سمت داده واقعی داشته باشند.
    let verdict = '';
    if (s.shorts_avg_views != null && s.longform_avg_views != null) {
      const better = s.shorts_avg_views > s.longform_avg_views ? 'شورتز' : 'ویدیوی بلند';
      const ratio = Math.max(s.shorts_avg_views, s.longform_avg_views)
        / Math.max(1, Math.min(s.shorts_avg_views, s.longform_avg_views));
      verdict = `<div class="verdict">در این نمونه، <strong>${better}</strong> به‌طور میانگین
        ${esc(Fmt.faDigits(ratio.toFixed(1).replace('.', '٫')))} برابر بازدید بیشتری گرفته است.</div>`;
    }
    return `<div class="section">
      <div class="section-head"><div><div class="section-title">شورتز در برابر ویدیوی بلند</div>
        <div class="section-sub">بر پایه ${Fmt.faDigits(total)} ویدیوی دسته‌بندی‌شده</div></div></div>
      <div class="grid grid-2">
        <div class="card">
          <div class="card-title">ترکیب انتشار</div>
          <div class="split-bar" title="شورتز ${Fmt.faDigits(s.shorts_count)} · بلند ${Fmt.faDigits(s.longform_count)}">
            <div class="split-shorts" style="width:${shortsPct.toFixed(1)}%"></div>
            <div class="split-long" style="width:${(100 - shortsPct).toFixed(1)}%"></div>
          </div>
          <div class="split-legend">
            <span><i class="dot-shorts"></i> شورتز: <strong>${Fmt.faDigits(s.shorts_count)}</strong>
              (${esc(Fmt.percent(shortsPct, 1))})</span>
            <span><i class="dot-long"></i> بلند: <strong>${Fmt.faDigits(s.longform_count)}</strong>
              (${esc(Fmt.percent(100 - shortsPct, 1))})</span>
          </div>
        </div>
        <div class="card">
          <div class="card-title">میانگین بازدید هر نوع</div>
          <div style="margin-top:12px">${Charts.barChart([
            { label: 'شورتز', value: s.shorts_avg_views },
            { label: 'ویدیوی بلند', value: s.longform_avg_views }
          ].filter((r) => r.value != null))}</div>
          ${s.shorts_avg_views == null || s.longform_avg_views == null
            ? `<div class="dim" style="margin-top:10px">${esc(Fmt.NA)} — یکی از دو نوع در این
                 نمونه ویدیویی با آمار بازدید ندارد.</div>` : ''}
          ${verdict}
        </div>
      </div>
    </div>`;
  }

  function renderCadence(h) {
    if (!h?.cadence?.length) return '';
    const rows = h.cadence.slice(-12);
    return `<div class="section">
      <div class="section-head"><div><div class="section-title">تناوب انتشار</div>
        <div class="section-sub">تعداد ویدیوهای منتشرشده در هر ماه (از نمونه تحلیل‌شده)</div></div></div>
      <div class="card">${Charts.barChart(rows.map((r) => ({
        label: faMonth(r.month), value: r.count
      })))}</div>
    </div>`;
  }

  /** «۲۰۲۶-۰۳» را به ماه شمسی خوانا تبدیل می‌کند. */
  function faMonth(iso) {
    const [y, m] = String(iso).split('-').map(Number);
    if (!y || !m) return iso;
    try {
      return new Date(Date.UTC(y, m - 1, 15))
        .toLocaleDateString('fa-IR', { year: 'numeric', month: 'short' });
    } catch (e) { return iso; }
  }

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
        <div class="mini-stat"><div class="mini-label">مشترکان</div>
          <div class="mini-value ${Fmt.isMissing(c.subscriber_count) ? 'na' : ''}">${esc(Fmt.compact(c.subscriber_count))}</div></div>
        <div class="mini-stat"><div class="mini-label">میانگین بازدید</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">میانه</div>
          <div class="mini-value ${Fmt.isMissing(m.median_views) ? 'na' : ''}">${esc(Fmt.compact(m.median_views))}</div></div>
        <div class="mini-stat"><div class="mini-label">بازدید روزانه</div>
          <div class="mini-value ${Fmt.isMissing(m.avg_views_per_day) ? 'na' : ''}">${esc(Fmt.compact(m.avg_views_per_day))}</div></div>
        <div class="mini-stat"><div class="mini-label">ویدیو در ماه</div>
          <div class="mini-value ${Fmt.isMissing(m.videos_per_month) ? 'na' : ''}">${esc(Fmt.compact(m.videos_per_month))}</div></div>
        <div class="mini-stat"><div class="mini-label">شورتز</div>
          <div class="mini-value ${Fmt.isMissing(m.shorts_ratio) ? 'na' : ''}">${
            Fmt.isMissing(m.shorts_ratio) ? Fmt.NA : esc(Fmt.percent(m.shorts_ratio, 1))}</div></div>
      </div>
      <div class="note">${Fmt.faDigits(c.stored_videos || 0)} ویدیو · به‌روزرسانی ${esc(Fmt.relative(c.last_analyzed_at))}</div>
      <div class="comp-actions">
        <button class="btn btn-sm" data-competitor="${c.id}">باز کردن</button>
        <button class="btn btn-sm" data-reanalyze="${c.id}">تحلیل دوباره</button>
        <button class="btn btn-sm" data-rename="${c.id}" data-name="${esc(c.display_name)}">تغییر نام</button>
        <button class="btn btn-sm btn-danger" data-delete="${c.id}" data-name="${esc(c.display_name)}">حذف</button>
      </div>
    </div>`;
  }

  /* ================================================================== */
  /* جزئیات رقیب                                                         */
  /* ================================================================== */
  const tableState = { sortKey: 'view_count', sortDir: 'desc', page: 1, pageSize: 15,
                       search: '', filter: 'all' };

  Views.competitor = {
    title: 'رقیب',
    subtitle: '',
    async render(el, params) {
      el.innerHTML = UI.loading('در حال بارگذاری رقیب…');
      let data;
      try { data = await API.competitor(params.id); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const { competitor: c, videos, metrics, revenue, settings } = data;
      global.App.setTitle(c.display_name, c.handle || c.channel_url || '');
      Object.assign(tableState, { page: 1, search: '', filter: 'all',
                                  sortKey: 'view_count', sortDir: 'desc' });

      const summary = metrics._summary || {};
      const titlePatterns = metrics._titles || {};
      const highlights = metrics._highlights || {};
      const currency = revenue?.currency || 'USD';

      el.innerHTML = `
        <div class="breadcrumb">
          <button data-nav="competitors">رقبا</button><span>›</span>
          <span>${esc(c.display_name)}</span>
        </div>

        <div class="card" style="margin-bottom:20px">
          <div class="comp-head" style="align-items:center">
            ${UI.avatar(c.avatar_url, c.display_name)}
            <div style="flex:1;min-width:0">
              <div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap">
                <h2 style="font-size:18px">${esc(c.display_name)}</h2>
                ${c.is_verified ? '<span class="badge badge-accent">✓ تأییدشده</span>' : ''}
                ${c.country ? `<span class="badge">${esc(c.country)}</span>` : ''}
              </div>
              <div class="comp-handle">
                ${c.channel_url ? `<a href="${esc(c.channel_url)}" target="_blank" rel="noopener">${esc(c.handle || c.channel_url)}</a>` : esc(c.handle || '')}
                · تحلیل‌شده ${esc(Fmt.relative(c.last_analyzed_at))}
              </div>
            </div>
            <div class="comp-actions">
              <button class="btn btn-sm" data-reanalyze="${c.id}">تحلیل دوباره</button>
              <button class="btn btn-sm" data-rename="${c.id}" data-name="${esc(c.display_name)}">تغییر نام</button>
              <button class="btn btn-sm" data-export-one="${c.id}">خروجی</button>
            </div>
          </div>
          ${c.description ? `<details class="tech" style="margin-top:12px">
            <summary>توضیحات کانال</summary>
            <div class="desc-box" style="margin-top:9px">${esc(Fmt.truncate(c.description, 2600))}</div>
          </details>` : ''}
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">شاخص‌های کانال</div>
            <div class="section-sub">سبز = دریافتی از یوتیوب · آبی = محاسبه‌شده توسط این برنامه</div></div></div>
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
          <div class="section-head"><div><div class="section-title">درآمد تخمینی</div>
            <div class="section-sub">${esc(revenue.disclaimer)} · RPM ${esc(Fmt.faDigits(String(revenue.rpm)))} ${esc(currency)}</div></div>
            <button class="btn btn-sm" data-set-rpm="${c.id}" data-rpm="${c.custom_rpm ?? ''}">تعیین RPM اختصاصی</button>
          </div>
          <div class="grid grid-4">${UI.statCards(revenue.metrics,
            Object.keys(revenue.metrics), { currency })}</div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">نمودارهای عملکرد</div>
            <div class="section-sub">ساخته‌شده از ${Fmt.faDigits(videos.length)} ویدیوی جمع‌آوری‌شده این کانال</div></div></div>
          <div class="grid grid-2">
            <div class="card chart-card">
              <div class="card-title">بازدید در طول زمان</div>
              <div class="card-sub">هر نقطه یک ویدیو است · خط‌چین، خط روند کمترین مربعات</div>
              <div style="margin-top:14px">${Charts.scatterChart(videos
                .filter((v) => v.timestamp && typeof v.view_count === 'number')
                .map((v) => ({ x: v.timestamp * 1000, y: v.view_count, label: v.title })))}</div>
            </div>
            <div class="card chart-card">
              <div class="card-title">توزیع بازدید</div>
              <div class="card-sub">چند ویدیو در هر بازه بازدید قرار می‌گیرند</div>
              <div style="margin-top:14px">${Charts.histogram(
                videos.map((v) => v.view_count).filter((v) => typeof v === 'number'))}</div>
            </div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">پربازده‌ترین ویدیوها</div>
            <div class="section-sub">۱۰ مورد برتر · شاخص رتبه‌بندی را عوض کنید</div></div>
            <select class="input" id="topSort">
              <option value="view_count">بازدید</option>
              <option value="like_count">پسند</option>
              <option value="comment_count">دیدگاه</option>
              <option value="views_per_day">بازدید روزانه</option>
              <option value="timestamp">تاریخ انتشار</option>
              <option value="duration">مدت</option>
            </select>
          </div>
          <div id="topVideos"></div>
        </div>

        ${renderWorstVideos(highlights)}
        ${renderShortsVsLong(highlights, summary)}
        ${renderCadence(highlights)}

        ${titlePatterns.patterns?.length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">الگوهای مشاهده‌شده در عنوان‌ها</div>
            <div class="section-sub">تحلیل قاعده‌محور نگارش روی ${Fmt.faDigits(titlePatterns.analyzed_titles)} عنوان ·
              میانگین طول ${esc(titlePatterns.avg_title_length == null ? Fmt.NA : Fmt.faDigits(String(titlePatterns.avg_title_length)))} نویسه.
              فقط توصیفی است — ادعایی درباره دلیل عملکرد ویدیوها نیست.</div></div></div>
          <div class="card"><div class="tag-row">
            ${titlePatterns.patterns.map((p) => `<span class="tag">${esc(p.label)}
              <strong>${Fmt.faDigits(p.count)}</strong> <span class="dim">(${esc(Fmt.percent(p.share, 1))})</span></span>`).join('')}
          </div></div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">همه ویدیوها</div>
            <div class="section-sub">در همه داده‌های جمع‌آوری‌شده جست‌وجو، مرتب‌سازی، فیلتر و صفحه‌بندی کنید</div></div></div>
          <div class="toolbar">
            <input class="search-input" id="videoSearch" placeholder="جست‌وجو در عنوان‌ها…" />
            <select class="input" id="videoFilter">
              <option value="all">همه ویدیوها</option>
              <option value="long">فقط ویدیوهای بلند</option>
              <option value="short">فقط شورتز</option>
              <option value="recent">۳۰ روز اخیر</option>
              <option value="top">۲۵٪ برتر بر پایه بازدید</option>
            </select>
            <select class="input" id="pageSize">
              <option value="15">۱۵ در هر صفحه</option>
              <option value="25">۲۵ در هر صفحه</option>
              <option value="50">۵۰ در هر صفحه</option>
            </select>
            <div class="spacer"></div>
            <span class="note" id="videoCount"></span>
          </div>
          <div id="videoTableArea"></div>
        </div>`;

      // --- ویدیوهای برتر ---
      const topSelect = el.querySelector('#topSort');
      const paintTop = () => {
        const key = topSelect.value;
        const ranked = [...videos]
          .filter((v) => !Fmt.isMissing(v[key]))
          .sort((a, b) => (b[key] || 0) - (a[key] || 0))
          .slice(0, 10);
        el.querySelector('#topVideos').innerHTML = ranked.length
          ? `<div class="table-wrap"><table><thead><tr>
              <th style="width:44px">#</th><th style="width:120px"></th><th>عنوان</th>
              <th class="num">بازدید</th><th class="num">پسند</th><th class="num">دیدگاه</th>
              <th class="num">تاریخ</th><th class="num">مدت</th><th class="num">بازدید روزانه</th>
            </tr></thead><tbody>${ranked.map((v, i) => `
              <tr><td class="dim">${Fmt.faDigits(i + 1)}</td>
                <td>${UI.thumbnail(v.thumbnail_url, v.video_id, 'thumb-sm')}</td>
                <td class="title-cell"><span class="title-link" data-video-open="${esc(v.video_id)}"
                  data-competitor="${c.id}">${esc(v.title || 'بدون عنوان')}</span>
                  ${v.is_short ? '<div class="title-meta"><span class="badge badge-warn" style="padding:1px 7px;font-size:10px">شورتز</span></div>' : ''}</td>
                <td class="num">${esc(Fmt.compact(v.view_count))}</td>
                <td class="num ${Fmt.isMissing(v.like_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.like_count))}</td>
                <td class="num ${Fmt.isMissing(v.comment_count) ? 'cell-na' : ''}">${esc(Fmt.compact(v.comment_count))}</td>
                <td class="num nowrap">${esc(Fmt.date(v.upload_date))}</td>
                <td class="num">${esc(Fmt.duration(v.duration))}</td>
                <td class="num">${esc(Fmt.compact(v.views_per_day))}</td>
              </tr>`).join('')}</tbody></table></div>`
          : UI.emptyState('▤', 'داده‌ای برای رتبه‌بندی نیست', 'هیچ ویدیویی مقداری برای این شاخص ندارد.');
      };
      topSelect.addEventListener('change', paintTop);
      paintTop();

      // --- جدول کامل ---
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
        countEl.textContent = `${Fmt.faDigits(filtered.length)} از ${Fmt.faDigits(videos.length)} ویدیو`;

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
  /* جزئیات ویدیو                                                        */
  /* ================================================================== */
  Views.video = {
    title: 'ویدیو',
    subtitle: '',
    async render(el, params) {
      el.innerHTML = UI.loading('در حال بارگذاری ویدیو…');
      let data;
      try { data = await API.video(params.videoId, params.competitorId); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const { video: v, competitor, metrics, title_analysis: ta } = data;
      global.App.setTitle(Fmt.truncate(v.title || 'ویدیو', 68), v.channel_name || '');

      el.innerHTML = `
        <div class="breadcrumb">
          ${competitor ? `<button data-nav="competitors">رقبا</button><span>›</span>
            <button data-competitor="${competitor.id}">${esc(competitor.display_name)}</button><span>›</span>` : ''}
          <span>ویدیو</span>
        </div>

        <div class="card video-hero" style="margin-bottom:20px">
          <div>${UI.thumbnail(v.thumbnail_url, v.video_id, '')
            .replace('class="thumb "', 'style="width:100%;aspect-ratio:16/9;border-radius:14px;object-fit:cover;border:1px solid var(--border)"')}</div>
          <div>
            <div class="video-title">${esc(v.title || 'بدون عنوان')}</div>
            <div class="tag-row" style="margin-top:11px">
              ${v.is_short ? '<span class="badge badge-warn">شورتز</span>' : '<span class="badge">ویدیوی بلند</span>'}
              ${v.live_status && v.live_status !== 'not_live' ? `<span class="badge">${esc(LIVE_LABELS[v.live_status] || v.live_status)}</span>` : ''}
              ${(v.categories || []).map((cat) => `<span class="badge">${esc(cat)}</span>`).join('')}
              ${v.detail_level === 'flat' ? '<span class="badge badge-warn">داده ناقص</span>' : ''}
            </div>
            <div class="meta-list">
              <div class="meta-row"><div class="meta-key">کانال</div><div class="meta-val">${esc(v.channel_name || Fmt.NA)}</div></div>
              <div class="meta-row"><div class="meta-key">شناسه ویدیو</div><div class="meta-val mono">${esc(v.video_id || Fmt.NA)}</div></div>
              <div class="meta-row"><div class="meta-key">نشانی</div><div class="meta-val">
                ${v.url ? `<a href="${esc(v.url)}" target="_blank" rel="noopener" class="mono">${esc(v.url)}</a>` : Fmt.NA}</div></div>
              <div class="meta-row"><div class="meta-key">تاریخ انتشار</div><div class="meta-val">
                ${esc(Fmt.date(v.upload_date))} <span class="dim">${esc(Fmt.relative(v.upload_date))}</span></div></div>
              <div class="meta-row"><div class="meta-key">مدت</div><div class="meta-val">${esc(Fmt.duration(v.duration))}</div></div>
            </div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">آمار ویدیو</div>
            <div class="section-sub">مقادیر دریافتی مستقیماً از یوتیوب می‌آیند</div></div></div>
          <div class="grid grid-4">
            <div class="stat"><div class="stat-label">بازدید ${UI.qualityPill(Fmt.isMissing(v.view_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.view_count) ? 'na' : ''}">${esc(Fmt.num(v.view_count))}</div></div>
            <div class="stat"><div class="stat-label">پسند ${UI.qualityPill(Fmt.isMissing(v.like_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.like_count) ? 'na' : ''}">${esc(Fmt.num(v.like_count))}</div>
              ${Fmt.isMissing(v.like_count) ? '<div class="stat-foot">برای این ویدیو منتشر نشده است</div>' : ''}</div>
            <div class="stat"><div class="stat-label">دیدگاه ${UI.qualityPill(Fmt.isMissing(v.comment_count) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.comment_count) ? 'na' : ''}">${esc(Fmt.num(v.comment_count))}</div>
              ${Fmt.isMissing(v.comment_count) ? '<div class="stat-foot">شاید دیدگاه‌ها غیرفعال یا پنهان باشند</div>' : ''}</div>
            <div class="stat"><div class="stat-label">مدت ${UI.qualityPill(Fmt.isMissing(v.duration) ? 'unavailable' : 'collected')}</div>
              <div class="stat-value ${Fmt.isMissing(v.duration) ? 'na' : ''}">${esc(Fmt.duration(v.duration))}</div></div>
          </div>
          <div class="grid grid-5" style="margin-top:14px">
            ${UI.statCards(metrics, ['views_per_day', 'days_online', 'like_rate',
                                     'comment_rate', 'engagement_rate', 'views_per_subscriber'])}
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">تحلیل عنوان</div>
            <div class="section-sub">${esc(ta.note || '')}</div></div></div>
          <div class="grid grid-2">
            <div class="card">
              <div class="card-title">الگوهای مشاهده‌شده</div>
              <div class="tag-row" style="margin-top:12px">
                ${ta.patterns?.length
                  ? ta.patterns.map((p) => `<span class="tag" title="مطابقت: ${esc((p.evidence || []).join('، '))}">${esc(p.label)}</span>`).join('')
                  : '<span class="dim">هیچ الگویی با مجموعه قواعد مطابقت نداشت.</span>'}
              </div>
              ${ta.patterns?.length ? `<details class="tech"><summary>چه چیزی مطابقت داشت</summary>
                <pre>${esc(ta.patterns.map((p) => `${p.label}: ${(p.evidence || []).join(', ')}`).join('\n'))}</pre>
              </details>` : ''}
            </div>
            <div class="card">
              <div class="card-title">ساختار عنوان</div>
              <div class="meta-list" style="margin-top:8px">
                ${Object.entries(ta.stats || {}).map(([k, val]) => `
                  <div class="meta-row"><div class="meta-key">${esc(TITLE_STAT_LABELS[k] || k.replace(/_/g, ' '))}</div>
                  <div class="meta-val">${esc(formatTitleStat(k, val))}</div></div>`).join('')}
              </div>
            </div>
          </div>
        </div>

        ${(v.tags || []).length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">برچسب‌ها</div>
            <div class="section-sub">${Fmt.faDigits((v.tags || []).length)} برچسب منتشرشده با این ویدیو</div></div></div>
          <div class="card"><div class="tag-row">
            ${v.tags.map((t) => `<span class="tag tag-plain">${esc(t)}</span>`).join('')}</div></div>
        </div>` : `<div class="section"><div class="card">
            <div class="card-title">برچسب‌ها</div>
            <p class="note" style="margin-top:8px">نامشخص — هیچ برچسبی برای این ویدیو دریافت نشد.</p></div></div>`}

        <div class="section">
          <div class="section-head"><div><div class="section-title">توضیحات</div></div></div>
          <div class="card">${v.description
            ? `<div class="desc-box">${esc(v.description)}</div>`
            : '<p class="note">نامشخص — توضیحاتی موجود نیست.</p>'}</div>
        </div>`;
    }
  };

  /* ================================================================== */
  /* مقایسه                                                              */
  /* ================================================================== */
  const compareState = { selected: new Set() };

  Views.compare = {
    title: 'مقایسه',
    subtitle: 'رقبا را انتخاب کنید تا کنار هم مقایسه شوند',
    async render(el) {
      el.innerHTML = UI.loading('در حال بارگذاری رقبا…');
      let data;
      try { data = await API.competitors(); } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];
      if (competitors.length < 1) {
        el.innerHTML = UI.emptyState('⇄', 'هنوز چیزی برای مقایسه نیست',
          'حداقل دو کانال را تحلیل کنید تا مقایسه فعال شود.',
          `<button class="btn btn-primary" data-nav="add">افزودن رقیب</button>`);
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
          <div class="card-head"><div><div class="card-title">انتخاب رقبا</div>
            <div class="card-sub">برای مقایسه کامل‌تر، دو مورد یا بیشتر انتخاب کنید</div></div>
            <div style="display:flex;gap:8px">
              <button class="btn btn-sm" id="selectAll">انتخاب همه</button>
              <button class="btn btn-sm" id="clearAll">پاک کردن</button>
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
          result.innerHTML = UI.emptyState('⇄', 'هیچ رقیبی انتخاب نشده',
            'حداقل یک رقیب را از بالا تیک بزنید.');
          return;
        }
        result.innerHTML = UI.loading('در حال ساخت مقایسه…');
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
    ['subscriber_count', 'مشترکان', 'collected'],
    ['total_views', 'کل بازدید کانال', 'collected'],
    ['video_count', 'تعداد کل ویدیوها', 'collected'],
    ['sample_size', 'ویدیوهای تحلیل‌شده', 'calculated'],
    ['avg_views', 'میانگین بازدید', 'calculated'],
    ['median_views', 'میانه بازدید', 'calculated'],
    ['max_views', 'بهترین ویدیو', 'calculated'],
    ['avg_views_per_day', 'میانگین بازدید روزانه', 'calculated'],
    ['videos_per_month', 'ویدیو در ماه', 'calculated'],
    ['upload_frequency_days', 'فاصله روزهای انتشار', 'calculated'],
    ['avg_duration', 'میانگین مدت', 'calculated'],
    ['shorts_ratio', 'سهم شورتز', 'calculated'],
    ['engagement_rate', 'نرخ تعامل', 'calculated'],
    ['views_per_subscriber', 'بازدید به ازای هر مشترک', 'calculated'],
    ['trend', 'روند اخیر', 'calculated']
  ];

  function renderComparison(cmp) {
    const rows = cmp.competitors || [];
    if (!rows.length) return UI.emptyState('⇄', 'چیزی انتخاب نشده', 'رقبا را از بالا انتخاب کنید.');
    const currency = cmp.currency;
    const metricRows = COMPARE_ROWS.concat(
      cmp.revenue_mode ? [['est_monthly_revenue', 'درآمد ماهانه تخمینی', 'estimated']] : []);

    const table = `<div class="table-wrap"><table>
      <thead><tr><th style="min-width:180px">شاخص</th>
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
      <p class="note" style="margin-top:10px">★ نشان‌دهنده بهترین مقدار آن شاخص میان رقبای
        انتخاب‌شده است. سلول‌های «نامشخص» یعنی مقدار در دسترس نبوده — صفر نیستند.</p>`;

    const chartData = (key) => rows.map((r, i) => ({
      label: r.display_name, value: r.metrics[key], color: Charts.PALETTE[i % Charts.PALETTE.length]
    }));

    const charts = `<div class="grid grid-2" style="margin-top:20px">
      <div class="card chart-card"><div class="card-title">میانگین بازدید</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('avg_views'))}</div></div>
      <div class="card chart-card"><div class="card-title">میانه بازدید</div>
        <div class="card-sub">نسبت به میانگین، کمتر تحت تأثیر یک ویدیوی وایرال است</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('median_views'))}</div></div>
      <div class="card chart-card"><div class="card-title">تناوب انتشار</div>
        <div class="card-sub">ویدیو در ماه، محاسبه‌شده از نمونه تحلیل‌شده</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('videos_per_month'),
          { format: (v) => Fmt.faDigits(v.toFixed(1).replace('.', '٫')) })}</div></div>
      <div class="card chart-card"><div class="card-title">میانگین بازدید روزانه</div>
        <div style="margin-top:14px">${Charts.barChart(chartData('avg_views_per_day'))}</div></div>
      <div class="card chart-card"><div class="card-title">شورتز در برابر ویدیوی بلند</div>
        <div style="margin-top:14px">${Charts.stackedRatio(rows.map((r) => ({
          label: r.display_name,
          shorts: (r.video_sample || []).filter((v) => v.is_short).length,
          long: (r.video_sample || []).filter((v) => !v.is_short).length
        })))}</div></div>
      <div class="card chart-card"><div class="card-title">توزیع عملکرد ویدیوها</div>
        <div class="card-sub">بازدید هر ویدیو در تمام ویدیوهای تحلیل‌شده</div>
        <div style="margin-top:14px">${Charts.groupedColumns(
          rows.map((r) => r.display_name),
          [{ name: 'بهترین', color: Charts.PALETTE[0],
             values: rows.map((r) => r.metrics.max_views ?? null) },
           { name: 'میانه', color: Charts.PALETTE[2],
             values: rows.map((r) => r.metrics.median_views ?? null) },
           { name: 'ضعیف‌ترین', color: Charts.PALETTE[3],
             values: rows.map((r) => r.metrics.min_views ?? null) }])}</div></div>
    </div>`;

    return `<div class="section">
      <div class="section-head"><div><div class="section-title">شاخص‌ها کنار هم</div>
        <div class="section-sub">هر مقدار یا از یوتیوب دریافت شده یا از نمونه جمع‌آوری‌شده
          محاسبه شده است</div></div>
        <button class="btn btn-sm" data-export-selected="${rows.map((r) => r.id).join(',')}">خروجی همین‌ها</button>
      </div>${table}</div>${charts}`;
  }

  /* ================================================================== */
  /* جدول رتبه‌بندی                                                       */
  /* ================================================================== */
  Views.leaderboard = {
    title: 'جدول رتبه‌بندی',
    subtitle: 'رقبای ذخیره‌شده را بر پایه هر شاخصی رتبه‌بندی کنید',
    async render(el, params) {
      const sortKey = params?.sort || 'avg_views';
      el.innerHTML = UI.loading('در حال ساخت جدول رتبه‌بندی…');
      let data;
      try { data = await API.leaderboard(sortKey); }
      catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const rows = data.rows || [];
      if (!rows.length) {
        el.innerHTML = UI.emptyState('▲', 'هنوز رقیبی وجود ندارد',
          'ابتدا کانال‌ها را تحلیل کنید تا اینجا رتبه‌بندی شوند.',
          `<button class="btn btn-primary" data-nav="add">افزودن رقیب</button>`);
        return;
      }
      const defs = data.metric_definitions || {};
      const available = Object.entries(defs).filter(([k]) =>
        k !== 'est_monthly_revenue' || data.revenue_mode);

      el.innerHTML = `
        <div class="toolbar">
          <label class="note">رتبه‌بندی بر پایه</label>
          <select class="input" id="lbSort">
            ${available.map(([k, d]) => `<option value="${k}" ${k === data.sort_key ? 'selected' : ''}>
              ${esc(d.label)}</option>`).join('')}
          </select>
          <div class="spacer"></div>
          <span class="note">${esc(data.note)}</span>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">صدرنشین هر شاخص</div>
            <div class="section-sub">قوی‌ترین رقیب در هر شاخص، به‌صورت مستقل سنجیده شده</div></div></div>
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
          <div class="section-head"><div><div class="section-title">رتبه‌بندی کامل</div>
            <div class="section-sub">مرتب‌شده بر پایه ${esc(defs[data.sort_key]?.label || data.sort_key)}
              ${defs[data.sort_key]?.higher_is_better ? '(بیشتر بهتر است)' : '(کمتر بهتر است)'}</div></div></div>
          <div class="table-wrap"><table>
            <thead><tr><th style="width:52px">#</th><th>رقیب</th>
              <th class="num">مشترکان</th><th class="num">میانگین بازدید</th><th class="num">میانه</th>
              <th class="num">بازدید روزانه</th><th class="num">ویدیو در ماه</th>
              <th class="num">تعامل</th>
              ${data.revenue_mode ? '<th class="num">درآمد ماهانه تخمینی</th>' : ''}
            </tr></thead><tbody>
            ${rows.map((r) => {
              const m = r.metrics;
              const medal = r.rank === 1 ? '🥇' : r.rank === 2 ? '🥈' : r.rank === 3 ? '🥉'
                : (r.rank ? Fmt.faDigits(r.rank) : '–');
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
  /* خروجی گرفتن                                                         */
  /* ================================================================== */
  Views.export = {
    title: 'خروجی گرفتن',
    subtitle: 'داده‌های جمع‌آوری‌شده را به صورت CSV یا JSON ذخیره کنید',
    async render(el) {
      el.innerHTML = UI.loading('در حال بارگذاری…');
      let data, exportsList;
      try {
        [data, exportsList] = await Promise.all([API.competitors(), API.exports()]);
      } catch (err) { el.innerHTML = UI.errorPanel(err); return; }
      const competitors = data.competitors || [];

      el.innerHTML = `
        <div class="grid grid-2" style="margin-bottom:22px">
          <div class="card">
            <div class="card-title">JSON ساختاریافته</div>
            <p class="note" style="margin:8px 0 16px">مجموعه داده کامل: مشخصات کانال، همه ویدیوهای
              جمع‌آوری‌شده، همه شاخص‌های محاسبه‌شده به همراه برچسب کیفیت، الگوهای عنوان و
              برآوردهای درآمد. بهترین قالب برای تحلیل عمیق‌تر در ابزارهای دیگر.</p>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn btn-primary" data-download="/api/export/json">خروجی JSON (همه)</button>
              <button class="btn" data-download="/api/export/json?download=false" data-preview="1">پیش‌نمایش</button>
            </div>
          </div>
          <div class="card">
            <div class="card-title">CSV خوانا</div>
            <p class="note" style="margin:8px 0 16px">مناسب صفحه‌گسترده. خروجی ویدیوها برای هر
              ویدیو یک سطر دارد؛ خروجی خلاصه برای هر رقیب یک سطر. مستقیماً در اکسل با نمایش
              درست متن فارسی باز می‌شود.</p>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn btn-primary" data-download="/api/export/csv?kind=videos">خروجی CSV ویدیوها</button>
              <button class="btn" data-download="/api/export/csv?kind=summary">خروجی CSV خلاصه</button>
            </div>
          </div>
        </div>

        ${competitors.length ? `<div class="section">
          <div class="section-head"><div><div class="section-title">خروجی از رقبای انتخاب‌شده</div>
            <div class="section-sub">اگر هیچ‌کدام را تیک نزنید، خروجی از همه گرفته می‌شود</div></div></div>
          <div class="card">
            <div class="grid grid-4" style="margin-bottom:16px">
              ${competitors.map((c) => `
                <label class="checkbox-row" data-exp="${c.id}">
                  <input type="checkbox" />
                  <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                    ${esc(c.display_name)}</span></label>`).join('')}
            </div>
            <div style="display:flex;gap:9px;flex-wrap:wrap">
              <button class="btn" id="expJson">خروجی JSON از انتخاب‌شده‌ها</button>
              <button class="btn" id="expCsv">خروجی CSV از انتخاب‌شده‌ها</button>
              <button class="btn btn-ghost" id="openFolder">باز کردن پوشه خروجی‌ها</button>
            </div>
          </div>
        </div>` : ''}

        <div class="section">
          <div class="section-head"><div><div class="section-title">فایل‌های خروجی ذخیره‌شده</div>
            <div class="section-sub mono">${esc(exportsList.folder)}</div></div></div>
          ${(exportsList.exports || []).length ? `<div class="table-wrap"><table>
            <thead><tr><th>فایل</th><th>نوع</th><th class="num">حجم</th><th class="num">زمان ساخت</th><th></th></tr></thead>
            <tbody>${exportsList.exports.map((f) => `<tr>
              <td class="mono">${esc(f.name)}</td>
              <td><span class="badge">${esc(f.kind.toUpperCase())}</span></td>
              <td class="num">${esc(Fmt.bytes(f.size_bytes))}</td>
              <td class="num nowrap">${esc(Fmt.relative(f.modified))}</td>
              <td class="num"><a class="btn btn-sm" href="/api/exports/${encodeURIComponent(f.name)}"
                download>دانلود</a></td></tr>`).join('')}</tbody></table></div>`
            : UI.emptyState('⤓', 'هنوز خروجی‌ای گرفته نشده', 'فایل‌های خروجی اینجا فهرست می‌شوند و در پوشه خروجی‌ها ذخیره می‌مانند.')}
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
                title: 'پیش‌نمایش JSON',
                body: `<pre style="max-height:52vh;overflow:auto;font-size:11px;font-family:var(--mono)">${
                  esc(JSON.stringify(payload, null, 2).slice(0, 20000))}</pre>`,
                buttons: [{ label: 'بستن', class: 'btn-ghost' }]
              });
            } catch (e) { UI.toast('bad', 'پیش‌نمایش ناموفق بود', String(e)); }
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
            res.opened ? 'پوشه باز شد' : 'پوشه خروجی‌ها', res.folder);
        } catch (e) { UI.toast('bad', 'باز کردن پوشه ممکن نشد', ''); }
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
    UI.toast('good', 'خروجی گرفتن آغاز شد', 'فایل در پوشه خروجی‌های شما هم ذخیره می‌شود.');
  }

  /* ================================================================== */
  /* تنظیمات و وضعیت سیستم                                               */
  /* ================================================================== */
  Views.settings = {
    title: 'تنظیمات و وضعیت سیستم',
    subtitle: 'ابزارهای محلی، گزینه‌های دریافت داده و فرض‌های درآمد',
    async render(el) {
      el.innerHTML = UI.loading('در حال بررسی سیستم شما…');
      let status, settings, logs;
      try {
        [status, settings, logs] = await Promise.all([API.status(), API.getSettings(), API.logs(12)]);
      } catch (err) { el.innerHTML = UI.errorPanel(err); return; }

      const icon = { ready: '✅', warning: '⚠️', missing: '❌' };
      el.innerHTML = `
        <div class="section">
          <div class="section-head"><div><div class="section-title">وضعیت سیستم</div>
            <div class="section-sub">فقط شناسایی می‌شود — این برنامه هرگز چیزی نصب یا به‌روزرسانی نمی‌کند</div></div>
            <button class="btn btn-sm" id="recheck">بررسی دوباره</button></div>
          <div class="card">
            ${status.checks.map((c) => `
              <div class="status-row">
                <div class="status-icon">${icon[c.status] || '•'}</div>
                <div style="flex:1">
                  <div class="status-name">${esc(c.name)}
                    ${c.required ? '' : '<span class="badge" style="font-size:10px;padding:1px 7px">اختیاری</span>'}</div>
                  <div class="status-detail">${esc(c.detail)}</div>
                  ${c.path ? `<div class="status-detail mono">${esc(Fmt.truncate(c.path, 84))}</div>` : ''}
                </div>
                <div class="status-version">${esc(c.version || 'پیدا نشد')}</div>
              </div>`).join('')}
          </div>
          ${renderRuntimePanel(status)}
          <div class="grid grid-4" style="margin-top:14px">
            <div class="stat"><div class="stat-label">سیستم‌عامل</div>
              <div class="stat-value" style="font-size:15px">${esc(status.app.platform)}</div></div>
            <div class="stat"><div class="stat-label">رقبای ذخیره‌شده</div>
              <div class="stat-value">${Fmt.faDigits(status.database.competitors)}</div></div>
            <div class="stat"><div class="stat-label">ویدیوهای ذخیره‌شده</div>
              <div class="stat-value">${Fmt.faDigits(status.database.videos)}</div></div>
            <div class="stat"><div class="stat-label">حجم پایگاه داده</div>
              <div class="stat-value" style="font-size:17px">${esc(Fmt.bytes(status.app.database_size_bytes))}</div>
              <div class="stat-foot mono">${esc(Fmt.truncate(status.app.database_path, 40))}</div></div>
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">تنظیمات دریافت داده</div>
            <div class="section-sub">مقادیر بالاتر داده بیشتری جمع می‌کنند اما کندتر هستند و احتمال
              محدود شدن از سوی یوتیوب را بیشتر می‌کنند</div></div></div>
          <div class="card">
            ${settingRow('تعداد ویدیو در هر کانال', 'چند ویدیوی اخیر جمع‌آوری شود (۱ تا ۲۰۰).',
              `<input type="number" class="input" id="set_max_videos" min="1" max="200" value="${settings.max_videos}">`)}
            ${settingRow('دریافت جزئیات کامل ویدیوها',
              'هر ویدیو جداگانه دریافت می‌شود تا پسند، دیدگاه، برچسب و تاریخ دقیق در دسترس باشد. خاموش کردن آن بسیار سریع‌تر است اما این فیلدها «نامشخص» می‌مانند.',
              switchHtml('set_deep_fetch', settings.deep_fetch))}
            ${settingRow('پردازش‌های هم‌زمان', 'تعداد درخواست‌های هم‌زمان yt-dlp هنگام دریافت جزئیات (۱ تا ۸).',
              `<input type="number" class="input" id="set_deep_workers" min="1" max="8" value="${settings.deep_workers}">`)}
            ${settingRow('بررسی بخش شورتز',
              'با تأیید اینکه یوتیوب کدام ویدیوها را شورتز می‌داند، دقت تفکیک شورتز از ویدیوی بلند را بالا می‌برد.',
              switchHtml('set_include_shorts_tab', settings.include_shorts_tab))}
            ${settingRow('مهلت شبکه', 'چند ثانیه تا انصراف از یک درخواست.',
              `<input type="number" class="input" id="set_socket_timeout" min="5" max="180" value="${settings.socket_timeout}">`)}
          </div>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">حالت درآمد</div>
            <div class="section-sub">فقط برآورد، بر پایه RPM که خودتان وارد می‌کنید. هرگز درآمد
              رسمی یوتیوب نیست.</div></div></div>
          <div class="card">
            ${settingRow('فعال کردن برآورد درآمد', 'درآمد ماهانه تخمینی را در سراسر برنامه نشان می‌دهد.',
              switchHtml('set_revenue_mode', settings.revenue_mode))}
            ${settingRow('RPM سراسری', 'درآمد تخمینی به ازای هر ۱۰۰۰ بازدید، به دلار. هر رقیب می‌تواند مقدار اختصاصی داشته باشد.',
              `<input type="number" step="0.1" min="0" class="input" id="set_global_rpm" value="${settings.global_rpm}">`)}
            ${settingRow('کد واحد پول', 'برچسب واحد پول برای نمایش، مثلاً USD، EUR یا IRR.',
              `<input type="text" class="input" id="set_currency_code" maxlength="6" value="${esc(settings.currency_code)}">`)}
            ${settingRow('نرخ تبدیل', 'هر ۱ دلار برابر چند واحد از پول شماست. دستی وارد می‌شود — هیچ نرخ زنده‌ای دریافت نمی‌شود.',
              `<input type="number" step="0.0001" min="0" class="input" id="set_currency_rate" value="${settings.currency_rate}">`)}
          </div>
        </div>

        <div style="display:flex;gap:9px;margin-bottom:26px">
          <button class="btn btn-primary" id="saveSettings">ذخیره تنظیمات</button>
          <span class="note" id="saveHint" style="align-self:center"></span>
        </div>

        <div class="section">
          <div class="section-head"><div><div class="section-title">گزارش دریافت‌های اخیر</div>
            <div class="section-sub">تاریخچه محلی برای عیب‌یابی</div></div></div>
          ${(logs.logs || []).length ? `<div class="table-wrap"><table>
            <thead><tr><th class="num" style="width:110px">زمان</th><th style="width:78px">نوع</th>
              <th style="width:82px">نتیجه</th><th>پیام</th></tr></thead>
            <tbody>${logs.logs.map((l) => `<tr>
              <td class="num nowrap dim">${esc(Fmt.relative(l.created_at))}</td>
              <td><span class="badge">${esc(KIND_LABELS[l.kind] || l.kind || '—')}</span></td>
              <td><span class="badge ${l.status === 'success' ? 'badge-good' : 'badge-bad'}">${
                esc(l.status === 'success' ? 'موفق' : 'ناموفق')}</span></td>
              <td>${esc(Fmt.truncate(l.message, 96))}
                ${l.technical ? `<details class="tech"><summary>جزئیات فنی</summary>
                  <pre>${esc(l.technical)}</pre></details>` : ''}</td>
            </tr>`).join('')}</tbody></table></div>`
            : UI.emptyState('▤', 'هنوز دریافتی انجام نشده', 'تلاش‌های تحلیل اینجا ثبت می‌شوند.')}
        </div>

        <div class="alert alert-info" style="margin-bottom:20px">
          <div class="alert-icon">🔒</div><div>
            <div class="alert-title">حریم خصوصی</div>
            <div class="alert-body">همه داده‌ها روی همین رایانه و در یک فایل SQLite محلی می‌مانند.
              بدون ورود به حساب، بدون کوکی، بدون سرویس ابری و بدون ارسال آمار. تنها ترافیک خروجی،
              خواندن صفحات عمومی یوتیوب توسط yt-dlp است.</div>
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
          UI.toast('good', 'تنظیمات ذخیره شد', 'از تحلیل بعدی اعمال می‌شود.');
          el.querySelector('#saveHint').textContent = 'ذخیره شد.';
        } catch (err) { UI.toast('bad', 'ذخیره ممکن نشد', err.message); }
      });
    }
  };

  /** جزئیات مفسر جاوااسکریپت و ابزارهای محیطی (Agent Reach / mcporter). */
  function renderRuntimePanel(status) {
    const rt = status.js_runtime;
    if (!rt) return '';
    const runtimes = (rt.all || []).map((r) => {
      const state = r.found
        ? (r.supported ? (rt.active === r.name ? 'فعال' : 'در دسترس') : 'نسخه قدیمی')
        : 'نصب نیست';
      const tone = !r.found ? 'q-unavailable'
        : (rt.active === r.name ? 'q-collected' : r.supported ? 'q-calculated' : 'q-estimated');
      return `<div class="runtime-line">
        <span class="q-pill ${tone}">${esc(state)}</span>
        <span class="runtime-name">${esc(r.name)}</span>
        <span class="dim">${esc(r.version || Fmt.NA)}</span>
        ${r.path ? `<span class="runtime-path">${esc(Fmt.truncate(r.path, 60))}</span>` : ''}
        ${r.error ? `<span class="dim">· ${esc(r.error)}</span>` : ''}
      </div>`;
    }).join('');

    const env = (status.environment || []).map((c) => `<div class="runtime-line">
      <span class="q-pill ${c.status === 'ready' ? 'q-collected' : 'q-unavailable'}">
        ${c.status === 'ready' ? 'نصب' : 'نصب نیست'}</span>
      <span class="runtime-name">${esc(c.name)}</span>
      <span class="dim">${esc(c.version || Fmt.NA)}</span>
      <span class="dim">· ${esc(c.detail)}</span>
    </div>`).join('');

    return `<details class="card" style="margin-top:14px">
      <summary style="cursor:pointer;font-weight:620">
        مفسر جاوااسکریپت و ابزارهای محیطی
        ${rt.active ? `<span class="badge badge-good">${esc(rt.active)}</span>`
                    : '<span class="badge badge-bad">هیچ مفسری فعال نیست</span>'}
      </summary>
      <div style="margin-top:12px">
        <div class="card-sub" style="margin-bottom:8px">yt-dlp برای حل چالش جاوااسکریپت
          یوتیوب به یکی از این‌ها نیاز دارد. مفسر پیش‌فرض خود yt-dlp «deno» است؛ این
          برنامه مفسر واقعاً نصب‌شده روی رایانه شما را صریحاً به آن معرفی می‌کند.</div>
        ${runtimes}
        ${env ? `<div class="card-sub" style="margin:14px 0 8px">ابزارهای محیطی
          (در تحلیل یوتیوب استفاده نمی‌شوند)</div>${env}` : ''}
      </div>
    </details>`;
  }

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
