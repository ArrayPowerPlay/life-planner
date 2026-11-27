/**
 * Bilingual UI texts (Vietnamese default, English). `t(key, params)` looks up
 * the current language and replaces `{name}` placeholders. The language is
 * reactive: changing `lang.code` re-renders every text.
 */
import { vi, en } from './messages';

export type Lang = 'vi' | 'en';

const saved = (() => { try { return localStorage.getItem('lang'); } catch { return null; } })();

/** Current UI language (synced with the server setting after login). */
export const lang = $state<{ code: Lang }>({ code: saved === 'en' ? 'en' : 'vi' });

/** Change the UI language and remember it on this device. */
export function setLang(code: Lang): void {
  lang.code = code;
  document.documentElement.lang = code;
  try { localStorage.setItem('lang', code); } catch { /* storage unavailable */ }
}

/** Translate `key`, substituting `{param}` placeholders. */
export function t(key: string, params: Record<string, string | number> = {}): string {
  const dict = lang.code === 'en' ? en : vi;
  let s = (dict as Record<string, string>)[key] ?? (vi as Record<string, string>)[key] ?? key;
  for (const [k, v] of Object.entries(params)) s = s.replaceAll(`{${k}}`, String(v));
  return s;
}

/** Localized exercise name. */
export const exName = (e: { name: string; name_vi?: string }) => (lang.code === 'vi' && e.name_vi ? e.name_vi : e.name);

/** Short weekday names, Monday first. */
export const weekdays = () => (lang.code === 'vi' ? ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']);

/** Month name for 0-based month index. */
export const monthName = (m: number) => (lang.code === 'vi' ? `Tháng ${m + 1}` : new Date(2000, m, 1).toLocaleString('en', { month: 'long' }));

/** Long human date, e.g. "Thứ Sáu, 27/11/2026". */
export function longDate(isoDate: string): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(y, m - 1, d);
  return dt.toLocaleDateString(lang.code === 'vi' ? 'vi-VN' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

/** Short date "27/11". */
export const shortDate = (isoDate: string) => `${+isoDate.slice(8, 10)}/${+isoDate.slice(5, 7)}`;
