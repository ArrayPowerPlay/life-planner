<!-- Body weight / waist log with a weight chart (one entry per day). -->
<script lang="ts">
  import { get, put, del } from '../lib/api';
  import { t, shortDate } from '../lib/i18n.svelte';
  import { todayIso } from '../lib/dates';
  import { notify } from '../lib/state.svelte';
  import LineChart from './LineChart.svelte';

  let rows = $state<any[]>([]);
  let f = $state({ date: todayIso(), weight: '' as string | number, waist: '' as string | number });

  async function load() { rows = await get('/body?limit=120'); }
  load();

  /** Save today's (or the chosen day's) measurement. */
  async function save(e: Event) {
    e.preventDefault();
    try {
      await put(`/body/${f.date}`, { weight_kg: f.weight === '' ? null : Number(f.weight), waist_cm: f.waist === '' ? null : Number(f.waist) });
      f.weight = ''; f.waist = '';
      notify(t('saved'));
      load();
    } catch (err: any) { notify(err.message, true); }
  }

  async function remove(d: string) { if (confirm(t('confirmDelete'))) { await del(`/body/${d}`); load(); } }
  const weights = $derived(rows.filter((r) => r.weight_kg).map((r) => ({ x: r.date, y: r.weight_kg })));
  const delta = $derived(weights.length > 1 ? weights[weights.length - 1].y - weights[0].y : null);
</script>

<section class="card">
  <h2>{t('body.title')}</h2>
  <form class="row wrap" onsubmit={save}>
    <input type="date" bind:value={f.date} style="max-width:160px" aria-label={t('event.date')} />
    <input type="number" step="0.1" min="0" bind:value={f.weight} placeholder={t('body.weight')} style="max-width:150px" />
    <input type="number" step="0.5" min="0" bind:value={f.waist} placeholder={t('body.waist')} style="max-width:150px" />
    <button class="primary" disabled={f.weight === '' && f.waist === ''}>{t('save')}</button>
  </form>
  {#if weights.length}
    <p class="small muted">{t('body.latest', { w: weights[weights.length - 1].y })}{delta !== null ? ` · ${delta >= 0 ? '+' : ''}${delta.toFixed(1)}kg ${t('body.since', { d: shortDate(weights[0].x) })}` : ''}</p>
    <LineChart points={weights} unit="kg" />
    <details>
      <summary class="small muted">{t('body.all')}</summary>
      <ul class="list small">
        {#each [...rows].reverse() as r (r.date)}
          <li class="row"><span class="grow">{shortDate(r.date)}/{r.date.slice(0, 4)}</span>
            <span>{r.weight_kg ? r.weight_kg + 'kg' : ''} {r.waist_cm ? '· ' + r.waist_cm + 'cm' : ''}</span>
            <button class="ghost icon small" onclick={() => remove(r.date)} aria-label={t('delete')}>✕</button></li>
        {/each}
      </ul>
    </details>
  {:else}<p class="empty">{t('gym.noData')}</p>{/if}
</section>
