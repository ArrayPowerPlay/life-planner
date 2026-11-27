/**
 * Global reactive app state (Svelte 5 runes): auth status, current route,
 * UI language and a toast message.
 */

/** Whether the browser holds a valid session (null = unknown yet). */
export const auth = $state<{ loggedIn: boolean | null }>({ loggedIn: null });

/** Current client-side route (pathname without query). */
export const route = $state({ path: location.pathname });

/** Toast message shown briefly at the bottom of the screen. */
export const toast = $state<{ text: string; error: boolean; n: number }>({ text: '', error: false, n: 0 });

/** Navigate to a client-side path without reloading. */
export function navigate(path: string): void {
  if (path === route.path) return;
  history.pushState({}, '', path);
  route.path = path;
  window.scrollTo(0, 0);
}

window.addEventListener('popstate', () => (route.path = location.pathname));

/** Show a short message; errors stay a little longer. */
export function notify(text: string, error = false): void {
  toast.text = text;
  toast.error = error;
  const n = ++toast.n;
  setTimeout(() => { if (toast.n === n) toast.text = ''; }, error ? 5000 : 2500);
}
