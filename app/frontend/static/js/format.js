/* Formatting helpers. Missing values always render as "N/A" - never as 0. */
(function (global) {
  'use strict';

  const NA = 'N/A';

  function isMissing(v) {
    return v === null || v === undefined || v === '' || Number.isNaN(v);
  }

  function num(v, decimals) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    return v.toLocaleString(undefined, {
      minimumFractionDigits: decimals || 0,
      maximumFractionDigits: decimals === undefined ? 0 : decimals
    });
  }

  /** Compact form: 1.2M, 340K, 8.5K */
  function compact(v) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    const abs = Math.abs(v);
    if (abs >= 1e9) return (v / 1e9).toFixed(abs >= 1e10 ? 0 : 1).replace(/\.0$/, '') + 'B';
    if (abs >= 1e6) return (v / 1e6).toFixed(abs >= 1e7 ? 0 : 1).replace(/\.0$/, '') + 'M';
    if (abs >= 1e3) return (v / 1e3).toFixed(abs >= 1e4 ? 0 : 1).replace(/\.0$/, '') + 'K';
    if (abs >= 100) return Math.round(v).toString();
    if (Number.isInteger(v)) return v.toString();
    return v.toFixed(abs < 1 ? 2 : 1);
  }

  function duration(seconds) {
    if (isMissing(seconds) || typeof seconds !== 'number') return NA;
    const s = Math.round(seconds);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    return h > 0
      ? `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
      : `${m}:${String(sec).padStart(2, '0')}`;
  }

  function date(iso) {
    if (isMissing(iso)) return NA;
    const d = new Date(iso.length === 10 ? iso + 'T00:00:00Z' : iso);
    if (isNaN(d.getTime())) return NA;
    return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
  }

  function relative(iso) {
    if (isMissing(iso)) return NA;
    const d = new Date(iso.length === 10 ? iso + 'T00:00:00Z' : iso);
    if (isNaN(d.getTime())) return NA;
    const days = Math.floor((Date.now() - d.getTime()) / 86400000);
    if (days < 0) return 'scheduled';
    if (days === 0) return 'today';
    if (days === 1) return 'yesterday';
    if (days < 30) return `${days}d ago`;
    if (days < 365) return `${Math.floor(days / 30)}mo ago`;
    const years = (days / 365).toFixed(1).replace(/\.0$/, '');
    return `${years}y ago`;
  }

  function percent(v, decimals) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    return v.toFixed(decimals === undefined ? 2 : decimals) + '%';
  }

  function money(v, currency) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    const symbol = { USD: '$', EUR: '€', GBP: '£', JPY: '¥', INR: '₹' }[currency];
    const formatted = v.toLocaleString(undefined, {
      minimumFractionDigits: Math.abs(v) < 100 ? 2 : 0,
      maximumFractionDigits: Math.abs(v) < 100 ? 2 : 0
    });
    return symbol ? `${symbol}${formatted}` : `${formatted} ${currency || ''}`.trim();
  }

  function bytes(v) {
    if (isMissing(v)) return NA;
    if (v < 1024) return v + ' B';
    if (v < 1048576) return (v / 1024).toFixed(1) + ' KB';
    return (v / 1048576).toFixed(1) + ' MB';
  }

  /** HTML-escape untrusted text (video titles, descriptions, error strings). */
  function esc(text) {
    if (isMissing(text)) return '';
    return String(text)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function truncate(text, max) {
    if (isMissing(text)) return '';
    const s = String(text);
    return s.length > max ? s.slice(0, max - 1) + '…' : s;
  }

  /** Format a value according to a metric key's semantics. */
  function metric(key, value, currency) {
    if (isMissing(value)) return NA;
    if (typeof value === 'string') return value;
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    if (/duration/.test(key)) return duration(value);
    if (/rate|ratio|share|pct|percent/.test(key) && !/views_per_sub/.test(key)) {
      return percent(value, value < 1 ? 3 : 2);
    }
    if (/revenue|rpm/.test(key)) return money(value, currency || 'USD');
    if (/views_per_subscriber/.test(key)) return value.toFixed(3);
    if (/per_month|per_week|frequency|days/.test(key)) {
      return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
    }
    if (/views|likes|comments|subscriber|count/.test(key)) return compact(value);
    return compact(value);
  }

  global.Fmt = {
    NA, isMissing, num, compact, duration, date, relative,
    percent, money, bytes, esc, truncate, metric
  };
})(window);
