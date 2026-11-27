<!--
  Root component: checks the session, shows the login page or the app shell
  (navigation + current page). Navigation is a bottom bar on phones and a
  side bar on wide screens.
-->
<script lang="ts">
  import { auth, route, navigate, toast } from './lib/state.svelte';
  import { t, lang, setLang, type Lang } from './lib/i18n.svelte';
  import { get } from './lib/api';
  import Login from './pages/Login.svelte';
  import Today from './pages/Today.svelte';
  import Calendar from './pages/Calendar.svelte';
  import Goals from './pages/Goals.svelte';
  import Gym from './pages/Gym.svelte';
  import Settings from './pages/Settings.svelte';

  const NAV = [
    { path: '/', key: 'nav.today', icon: 'M12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6l1.4 1.4m10 10 1.4 1.4m0-12.8-1.4 1.4m-10 10-1.4 1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z' },
    { path: '/calendar', key: 'nav.calendar', icon: 'M7 3v3m10-3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z' },
    { path: '/goals', key: 'nav.goals', icon: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-4a5 5 0 1 0 0-10 5 5 0 0 0 0 10Zm0-4a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z' },
    { path: '/gym', key: 'nav.gym', icon: 'M6 7v10M3 9v6m15-8v10m3-8v6M6 12h12' },
    { path: '/settings', key: 'nav.settings', icon: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14.5 3h-5l-.4 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2l.4 2.6h5l.4-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z' },
  ];

  /** Ask the server whether we are logged in, then load the language setting. */
  async function boot() {
    try {
      const me = await get<{ authenticated: boolean }>('/auth/me');
      auth.loggedIn = me.authenticated;
    } catch {
      auth.loggedIn = false;
    }
  }
  boot();

  $effect(() => {
    if (auth.loggedIn) get('/settings').then((s) => setLang(s.language as Lang)).catch(() => {});
  });

  const section = $derived('/' + (route.path.split('/')[1] ?? ''));

  /** Intercept clicks on internal links so they use client-side navigation. */
  function onClick(e: MouseEvent) {
    const a = (e.target as HTMLElement).closest('a');
    if (!a || a.target || e.metaKey || e.ctrlKey) return;
    const href = a.getAttribute('href');
    if (href?.startsWith('/')) {
      e.preventDefault();
      navigate(href);
    }
  }
</script>

<svelte:window onclick={onClick} />

{#if auth.loggedIn === null}
  <div class="boot muted">…</div>
{:else if !auth.loggedIn}
  <Login />
{:else}
  {#key lang.code}
    <div class="shell">
      <nav>
        <div class="brand">Life Planner</div>
        {#each NAV as n}
          <a href={n.path} class:on={section === n.path}>
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d={n.icon} /></svg>
            <span>{t(n.key)}</span>
          </a>
        {/each}
      </nav>
      <main>
        {#if section === '/calendar'}<Calendar />
        {:else if section === '/goals'}<Goals />
        {:else if section === '/gym'}<Gym />
        {:else if section === '/settings'}<Settings />
        {:else}<Today />{/if}
      </main>
    </div>
  {/key}
{/if}

{#if toast.text}
  <div class="toast" class:error={toast.error} role="status">{toast.text}</div>
{/if}

<style>
  .boot { display: grid; place-items: center; height: 100vh; }
  .shell { display: flex; min-height: 100vh; }
  nav {
    width: 210px; flex: none; position: sticky; top: 0; height: 100vh; padding: 18px 12px;
    background: var(--surface); border-right: 1px solid var(--border); display: flex; flex-direction: column; gap: 2px;
  }
  .brand { font-weight: 700; font-size: 1.05rem; padding: 4px 12px 16px; }
  nav a { display: flex; align-items: center; gap: 10px; padding: 9px 12px; border-radius: 9px; color: var(--muted); }
  nav a:hover { background: var(--surface-2); }
  nav a.on { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
  main { flex: 1; min-width: 0; padding: 22px 26px 40px; max-width: 1100px; }
  .toast {
    position: fixed; left: 50%; bottom: 84px; transform: translateX(-50%); background: var(--text); color: var(--surface);
    padding: 9px 16px; border-radius: 10px; z-index: 100; max-width: 90vw; font-size: 0.9rem;
  }
  .toast.error { background: var(--danger); color: #fff; }
  @media (max-width: 760px) {
    .shell { display: block; }
    nav {
      position: fixed; bottom: 0; top: auto; left: 0; right: 0; width: auto; height: auto; z-index: 50;
      flex-direction: row; justify-content: space-around; padding: 6px 4px calc(6px + env(safe-area-inset-bottom));
      border-right: none; border-top: 1px solid var(--border);
    }
    .brand { display: none; }
    nav a { flex-direction: column; gap: 2px; font-size: 0.7rem; padding: 4px 6px; }
    nav a.on { background: transparent; }
    main { padding: 16px 14px 96px; }
  }
</style>
