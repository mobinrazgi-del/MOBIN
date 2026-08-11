/* Thin fetch wrapper around the local API. Normalises error payloads. */
(function (global) {
  'use strict';

  async function request(path, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.body && typeof opts.body !== 'string') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.body);
    }
    let response;
    try {
      response = await fetch(path, opts);
    } catch (networkError) {
      throw {
        code: 'server_unreachable',
        message: 'Cannot reach the local application server.',
        hint: 'The window running the app may have been closed. Re-run run.bat.',
        technical: String(networkError)
      };
    }
    const text = await response.text();
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch (e) { data = { raw: text }; }
    }
    if (!response.ok) {
      const err = (data && data.error) || {};
      throw {
        code: err.code || `http_${response.status}`,
        message: err.message || (data && data.detail) || `Request failed (${response.status})`,
        hint: err.hint || '',
        technical: err.technical || (text || '').slice(0, 2000)
      };
    }
    return data;
  }

  const API = {
    status: () => request('/api/status'),
    logs: (limit) => request(`/api/logs?limit=${limit || 25}`),

    getSettings: () => request('/api/settings'),
    saveSettings: (payload) => request('/api/settings', { method: 'POST', body: payload }),

    detect: (url) => request('/api/detect', { method: 'POST', body: { url } }),
    analyze: (url) => request('/api/analyze', { method: 'POST', body: { url } }),
    job: (id) => request(`/api/analyze/${id}`),
    jobs: () => request('/api/jobs'),

    competitors: () => request('/api/competitors'),
    competitor: (id) => request(`/api/competitors/${id}`),
    patchCompetitor: (id, payload) =>
      request(`/api/competitors/${id}`, { method: 'PATCH', body: payload }),
    deleteCompetitor: (id) => request(`/api/competitors/${id}`, { method: 'DELETE' }),
    reanalyze: (id) => request(`/api/competitors/${id}/reanalyze`, { method: 'POST' }),

    video: (videoId, competitorId) =>
      request(`/api/videos/${videoId}` + (competitorId ? `?competitor_id=${competitorId}` : '')),

    compare: (ids) => request(`/api/compare?ids=${ids.join(',')}`),
    leaderboard: (sort) => request(`/api/leaderboard?sort=${encodeURIComponent(sort || 'avg_views')}`),

    exports: () => request('/api/exports'),
    openExportFolder: () => request('/api/exports/open-folder', { method: 'POST' }),

    /** Poll a job until it finishes; onUpdate fires on every tick. */
    async pollJob(jobId, onUpdate, intervalMs) {
      const wait = intervalMs || 900;
      for (;;) {
        const job = await API.job(jobId);
        if (onUpdate) onUpdate(job);
        if (job.status === 'done' || job.status === 'failed') return job;
        await new Promise((r) => setTimeout(r, wait));
      }
    }
  };

  global.API = API;
})(window);
