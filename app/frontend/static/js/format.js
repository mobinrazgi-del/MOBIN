/* توابع قالب‌بندی. مقادیر موجود نبودن همیشه «نامشخص» نمایش داده می‌شوند - هرگز صفر. */
(function (global) {
  'use strict';

  const NA = 'نامشخص';
  const LOCALE = 'fa-IR';

  function isMissing(v) {
    return v === null || v === undefined || v === '' || Number.isNaN(v);
  }

  /** تبدیل ارقام لاتین به ارقام فارسی. */
  function faDigits(text) {
    return String(text).replace(/[0-9]/g, (d) => '۰۱۲۳۴۵۶۷۸۹'[d]);
  }

  function num(v, decimals) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    return v.toLocaleString(LOCALE, {
      minimumFractionDigits: decimals || 0,
      maximumFractionDigits: decimals === undefined ? 0 : decimals
    });
  }

  /** شکل فشرده: ۱٫۲ میلیون · ۳۴۰ هزار · ۸٫۵ هزار */
  function compact(v) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    const abs = Math.abs(v);
    const shorten = (value, digits, suffix) =>
      faDigits((value).toFixed(digits).replace(/\.0$/, '').replace('.', '٫')) + ' ' + suffix;
    if (abs >= 1e9) return shorten(v / 1e9, abs >= 1e10 ? 0 : 1, 'میلیارد');
    if (abs >= 1e6) return shorten(v / 1e6, abs >= 1e7 ? 0 : 1, 'میلیون');
    if (abs >= 1e3) return shorten(v / 1e3, abs >= 1e4 ? 0 : 1, 'هزار');
    if (abs >= 100) return num(Math.round(v));
    if (Number.isInteger(v)) return num(v);
    return num(v, abs < 1 ? 2 : 1);
  }

  function duration(seconds) {
    if (isMissing(seconds) || typeof seconds !== 'number') return NA;
    const s = Math.round(seconds);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    const text = h > 0
      ? `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
      : `${m}:${String(sec).padStart(2, '0')}`;
    return faDigits(text);
  }

  function toDate(iso) {
    if (isMissing(iso)) return null;
    const d = new Date(String(iso).length === 10 ? iso + 'T00:00:00Z' : iso);
    return isNaN(d.getTime()) ? null : d;
  }

  /** تاریخ شمسی (هجری خورشیدی). */
  function date(iso) {
    const d = toDate(iso);
    if (!d) return NA;
    try {
      return d.toLocaleDateString(LOCALE, { year: 'numeric', month: 'long', day: 'numeric' });
    } catch (e) {
      return d.toISOString().slice(0, 10);
    }
  }

  function relative(iso) {
    const d = toDate(iso);
    if (!d) return NA;
    const days = Math.floor((Date.now() - d.getTime()) / 86400000);
    if (days < 0) return 'زمان‌بندی‌شده';
    if (days === 0) return 'امروز';
    if (days === 1) return 'دیروز';
    if (days < 30) return `${faDigits(days)} روز پیش`;
    if (days < 365) return `${faDigits(Math.floor(days / 30))} ماه پیش`;
    const years = (days / 365).toFixed(1).replace(/\.0$/, '').replace('.', '٫');
    return `${faDigits(years)} سال پیش`;
  }

  function percent(v, decimals) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    return faDigits(v.toFixed(decimals === undefined ? 2 : decimals).replace('.', '٫')) + '٪';
  }

  const CURRENCY_LABEL = {
    USD: 'دلار', EUR: 'یورو', GBP: 'پوند', JPY: 'ین', INR: 'روپیه',
    IRR: 'ریال', IRT: 'تومان', AED: 'درهم', TRY: 'لیر'
  };

  function money(v, currency) {
    if (isMissing(v) || typeof v !== 'number') return NA;
    const formatted = v.toLocaleString(LOCALE, {
      minimumFractionDigits: Math.abs(v) < 100 ? 2 : 0,
      maximumFractionDigits: Math.abs(v) < 100 ? 2 : 0
    });
    const label = CURRENCY_LABEL[currency] || currency || '';
    return label ? `${formatted} ${label}` : formatted;
  }

  function bytes(v) {
    if (isMissing(v)) return NA;
    if (v < 1024) return `${num(v)} بایت`;
    if (v < 1048576) return `${num(v / 1024, 1)} کیلوبایت`;
    return `${num(v / 1048576, 1)} مگابایت`;
  }

  /** فرار دادن متن غیرقابل‌اعتماد (عنوان ویدیو، توضیحات، متن خطا). */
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

  function bool(v) {
    return v ? 'بله' : 'خیر';
  }

  /** قالب‌بندی یک مقدار بر پایه معنای کلید شاخص. */
  function metric(key, value, currency) {
    if (isMissing(value)) return NA;
    if (typeof value === 'string') return value;
    if (typeof value === 'boolean') return bool(value);
    if (/duration/.test(key)) return duration(value);
    if (/rate|ratio|share|pct|percent/.test(key) && !/views_per_sub/.test(key)) {
      return percent(value, value < 1 ? 3 : 2);
    }
    if (/revenue|rpm/.test(key)) return money(value, currency || 'USD');
    if (/views_per_subscriber/.test(key)) return faDigits(value.toFixed(3).replace('.', '٫'));
    if (/per_month|per_week|frequency|days/.test(key)) {
      return value.toLocaleString(LOCALE, { maximumFractionDigits: 2 });
    }
    if (/views|likes|comments|subscriber|count/.test(key)) return compact(value);
    return compact(value);
  }

  global.Fmt = {
    NA, LOCALE, isMissing, faDigits, num, compact, duration, date, relative,
    percent, money, bytes, esc, truncate, bool, metric
  };
})(window);
