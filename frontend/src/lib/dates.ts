/**
 * Date helpers working on *local* dates as `YYYY-MM-DD` strings, which is what
 * the API uses. Weeks start on Monday.
 */

/** Format a Date as `YYYY-MM-DD` using local time. */
export function iso(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** Parse `YYYY-MM-DD` as a local Date at midnight. */
export function parse(s: string): Date {
  const [y, m, d] = s.slice(0, 10).split('-').map(Number);
  return new Date(y, m - 1, d);
}

/** Today's local date as ISO string. */
export const todayIso = () => iso(new Date());

/** Add `n` days to an ISO date. */
export function addDays(s: string, n: number): string {
  const d = parse(s);
  d.setDate(d.getDate() + n);
  return iso(d);
}

/** Add `n` months (clamped to month length) to an ISO date. */
export function addMonths(s: string, n: number): string {
  const d = parse(s);
  const day = d.getDate();
  d.setDate(1);
  d.setMonth(d.getMonth() + n);
  const last = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
  d.setDate(Math.min(day, last));
  return iso(d);
}

/** Monday of the week containing `s`. */
export function weekStart(s: string): string {
  const d = parse(s);
  return addDays(s, -((d.getDay() + 6) % 7));
}

/** First day of the month containing `s`. */
export const monthStart = (s: string) => s.slice(0, 8) + '01';

/** Last day of the month containing `s`. */
export function monthEnd(s: string): string {
  const d = parse(s);
  return iso(new Date(d.getFullYear(), d.getMonth() + 1, 0));
}

/** `HH:MM` from an ISO datetime string. */
export const hhmm = (dt: string) => dt.slice(11, 16);

/** Weekday index with Monday = 0. */
export const weekdayMon0 = (s: string) => (parse(s).getDay() + 6) % 7;
