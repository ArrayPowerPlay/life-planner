<!--
  Settings: UI language, LLM provider/model (models fetched live from the
  provider API), push notifications on this device, and logout.
-->
<script lang="ts">
  import { get, patch, post, qs } from '../lib/api';
  import { t, setLang, type Lang } from '../lib/i18n.svelte';
  import { auth, notify } from '../lib/state.svelte';
  import { pushSupported, currentSubscription, enablePush, disablePush } from '../lib/push';

  let s = $state<any>(null);
  let models = $state<string[]>([]);
  let modelsErr = $state('');
  let pushOn = $state(false);
  let busy = $state(false);
  let feed = $state('');
  get('/calendar/feed-url').then((r) => (feed = r.url)).catch(() => {});

  /** Copy the calendar feed URL to the clipboard. */
  async function copyFeed() {
    try { await navigator.clipboard.writeText(feed); notify(t('set.copied')); }
    catch { notify(feed); }
  }

  async function load() {
    s = await get('/settings');
    pushOn = !!(await currentSubscription());
    loadModels();
  }
  load();

  /** Fetch the model list of the selected provider. */
  async function loadModels() {
    models = [];
    modelsErr = '';
    if (!s.providers.find((p: any) => p.name === s.llm_provider)?.configured) return;
    try { models = await get(`/llm/models${qs({ provider: s.llm_provider })}`); }
    catch (err: any) { modelsErr = err.message; }
  }

  /** Save some settings. */
  async function save(changes: Record<string, string>) {
    s = await patch('/settings', changes);
    if (changes.language) setLang(changes.language as Lang);
    notify(t('saved'));
  }

  async function changeProvider(p: string) {
    s = await patch('/settings', { llm_provider: p, llm_model: '' });
    loadModels();
  }

  /** Turn push notifications on/off for this device. */
  async function togglePush() {
    busy = true;
    try {
      if (pushOn) await disablePush(); else await enablePush();
      pushOn = !pushOn;
    } catch (err: any) {
      notify(err.message === 'permission' ? t('push.denied') : err.message === 'no-sw' ? t('push.noSw') : err.message, true);
    } finally { busy = false; }
  }

  async function test() {
    const r = await post('/push/test');
    notify(t('push.sent', { n: r.delivered }));
  }

  async function logout() { await post('/auth/logout'); auth.loggedIn = false; }
</script>

{#if s}
  <h1>{t('nav.settings')}</h1>
  <div class="grid2">
    <section class="card stack">
      <h2>{t('set.language')}</h2>
      <div class="tabs">
        <button class:on={s.language === 'vi'} onclick={() => save({ language: 'vi' })}>Tiếng Việt</button>
        <button class:on={s.language === 'en'} onclick={() => save({ language: 'en' })}>English</button>
      </div>
      <p class="small muted">{t('set.timezone')}: {s.timezone}</p>
    </section>

    <section class="card stack">
      <h2>{t('set.notifications')}</h2>
      {#if pushSupported()}
        <label class="row"><input type="checkbox" checked={pushOn} disabled={busy} onchange={togglePush} /> {t('set.pushThisDevice')}</label>
        {#if pushOn}<button onclick={test}>{t('set.pushTest')}</button>{/if}
        <p class="small muted">{t('set.pushHint')}</p>
      {:else}<p class="small muted">{t('push.unsupported')}</p>{/if}
    </section>

    <section class="card stack">
      <h2>{t('set.ai')}</h2>
      <label class="field">{t('set.provider')}
        <select value={s.llm_provider} onchange={(e) => changeProvider((e.target as HTMLSelectElement).value)}>
          {#each s.providers as p}<option value={p.name}>{p.name === 'gemini' ? 'Google Gemini' : 'OpenAI-compatible'}{p.configured ? '' : ` (${t('set.noKey')})`}</option>{/each}
        </select>
      </label>
      <label class="field">{t('set.model')}
        {#if models.length}
          <select value={s.llm_model} onchange={(e) => save({ llm_model: (e.target as HTMLSelectElement).value })}>
            {#if !models.includes(s.llm_model)}<option value={s.llm_model}>{s.llm_model}</option>{/if}
            {#each models as m}<option value={m}>{m}</option>{/each}
          </select>
        {:else}
          <input value={s.llm_model} onchange={(e) => save({ llm_model: (e.target as HTMLInputElement).value })} />
        {/if}
      </label>
      {#if modelsErr}<p class="small err">{t('set.modelsErr')}: {modelsErr}</p>{/if}
      <p class="small muted">{t('set.keyHint')}</p>
    </section>

    <section class="card stack">
      <h2>{t('set.feed')}</h2>
      <p class="small muted">{t('set.feedHint')}</p>
      <div class="row"><input readonly value={feed} onfocus={(e) => (e.target as HTMLInputElement).select()} /><button onclick={copyFeed}>{t('set.copy')}</button></div>
    </section>

    <section class="card stack">
      <h2>{t('set.account')}</h2>
      <a class="btn" href="/api/backup" download target="_self">{t('set.backup')}</a>
      <p class="small muted">{t('set.backupHint')}</p>
      <button class="danger" onclick={logout}>{t('set.logout')}</button>
    </section>
  </div>
{/if}

<style>.err { color: var(--danger); word-break: break-word; }</style>
