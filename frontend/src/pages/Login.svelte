<!-- Login page: single password field (single-user app). -->
<script lang="ts">
  import { post } from '../lib/api';
  import { auth } from '../lib/state.svelte';
  import { t } from '../lib/i18n.svelte';

  let password = $state('');
  let error = $state('');
  let busy = $state(false);

  /** Submit the password; on success the app shell is shown. */
  async function submit(e: Event) {
    e.preventDefault();
    busy = true;
    error = '';
    try {
      await post('/auth/login', { password });
      auth.loggedIn = true;
    } catch (err: any) {
      error = err.status === 429 ? t('login.tooMany') : t('login.wrong');
    } finally {
      busy = false;
    }
  }
</script>

<div class="wrap">
  <form class="card" onsubmit={submit}>
    <img src="/icon.svg" alt="" width="52" height="52" />
    <h1>Life Planner</h1>
    <p class="muted small">{t('login.hint')}</p>
    <!-- svelte-ignore a11y_autofocus -->
    <input type="password" bind:value={password} placeholder={t('login.password')} autocomplete="current-password" autofocus />
    {#if error}<p class="err small">{error}</p>{/if}
    <button class="primary" disabled={busy || !password}>{t('login.submit')}</button>
  </form>
</div>

<style>
  .wrap { min-height: 100vh; display: grid; place-items: center; padding: 16px; }
  form { width: 100%; max-width: 340px; display: flex; flex-direction: column; gap: 12px; text-align: center; padding: 28px 24px; }
  img { margin: 0 auto; }
  button { justify-content: center; }
  .err { color: var(--danger); margin: 0; }
</style>
