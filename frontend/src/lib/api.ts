/**
 * Thin JSON client for the backend `/api`.
 *
 * Every request sends the session cookie. A 401 flips the global `auth`
 * state so the app shows the login screen.
 */
import { auth } from './state.svelte';

/** Error carrying the HTTP status and the server's `detail` message. */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Perform a request and decode JSON (or return undefined for 204). */
export async function api<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    credentials: 'same-origin',
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && !path.startsWith('/auth/')) auth.loggedIn = false;
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let msg = res.statusText;
    if (data?.detail) msg = typeof data.detail === 'string' ? data.detail : data.detail.map((d: any) => d.msg).join('; ');
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

export const get = <T = any>(p: string) => api<T>('GET', p);
export const post = <T = any>(p: string, b?: unknown) => api<T>('POST', p, b ?? {});
export const put = <T = any>(p: string, b: unknown) => api<T>('PUT', p, b);
export const patch = <T = any>(p: string, b: unknown) => api<T>('PATCH', p, b);
export const del = (p: string) => api('DELETE', p);

/** Build a query string from defined values. */
export function qs(params: Record<string, string | number | undefined | null>): string {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null) s.set(k, String(v));
  return `?${s}`;
}
