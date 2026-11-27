<!--
  Goals page: pick a period kind (day/week/month/year), browse periods and
  manage goals. Goals can be checkbox or measurable, and may be linked to a
  goal of a longer period.
-->
<script lang="ts">
  import { get, post, patch, qs } from '../lib/api';
  import { t, longDate, monthName, shortDate } from '../lib/i18n.svelte';
  import { addDays, addMonths, todayIso, weekStart, parse } from '../lib/dates';
  import { notify } from '../lib/state.svelte';
  import GoalItem from '../components/GoalItem.svelte';
  import Modal from '../components/Modal.svelte';

  type P = 'day' | 'week' | 'month' | 'year';
  const KINDS: P[] = ['day', 'week', 'month', 'year'];
  let period = $state<P>('week');
  let cursor = $state(todayIso());
  let goals = $state<any[]>([]);
  let parents = $state<any[]>([]);
  let form = $state<any>(null);

  /** Load goals of the current period and possible parent goals. */
  async function load() {
    goals = await get(`/goals${qs({ date: cursor, period })}`);
    const longer = KINDS.slice(KINDS.indexOf(period) + 1);
    parents = (await Promise.all(longer.map((k) => get(`/goals${qs({ date: cursor, period: k })}`)))).flat();
  }
  $effect(() => { period; cursor; load(); });

  function step(n: number) {
    cursor = period === 'day' ? addDays(cursor, n) : period === 'week' ? addDays(cursor, 7 * n) : period === 'month' ? addMonths(cursor, n) : addMonths(cursor, 12 * n);
  }

  const label = $derived.by(() => {
    if (period === 'day') return longDate(cursor);
    if (period === 'week') { const s = weekStart(cursor); return `${t('goal.week')} ${shortDate(s)} – ${shortDate(addDays(s, 6))}`; }
    if (period === 'month') return `${monthName(parse(cursor).getMonth())} ${cursor.slice(0, 4)}`;
    return `${t('goal.year')} ${cursor.slice(0, 4)}`;
  });

  const openNew = () => (form = { id: null, title: '', note: '', measurable: false, target: '', unit: '', parent_id: '' });
  const openEdit = (g: any) => (form = { id: g.id, title: g.title, note: g.note, measurable: !!g.target_value, target: g.target_value ?? '', unit: g.unit, parent_id: g.parent_id ?? '', current: g.current_value });

  /** Create or update a goal from the form. */
  async function save(e: Event) {
    e.preventDefault();
    const target = form.measurable && form.target ? Number(form.target) : null;
    const parent = form.parent_id === '' ? null : Number(form.parent_id);
    try {
      if (form.id) {
        await patch(`/goals/${form.id}`, { title: form.title, note: form.note, unit: form.unit, target_value: target ?? undefined,
          clear_target: !target, parent_id: parent ?? undefined, clear_parent: parent === null });
      } else {
        await post('/goals', { title: form.title, note: form.note, period, date: cursor, target_value: target, unit: form.unit, parent_id: parent });
      }
      form = null;
      load();
    } catch (err: any) { notify(err.message, true); }
  }

  const done = $derived(goals.filter((g) => g.status === 'done').length);
  const childrenOf = (id: number) => goals.filter((g) => g.parent_id === id);
</script>

<div class="row spread wrap head">
  <h1>{t('nav.goals')}</h1>
  <div class="tabs">{#each KINDS as k}<button class:on={period === k} onclick={() => (period = k)}>{t('period.' + k)}</button>{/each}</div>
</div>

<div class="card">
  <div class="row spread wrap">
    <div class="row">
      <button class="icon" onclick={() => step(-1)} aria-label="prev">‹</button>
      <button onclick={() => (cursor = todayIso())}>{t('cal.today')}</button>
      <button class="icon" onclick={() => step(1)} aria-label="next">›</button>
      <b class="plabel">{label}</b>
    </div>
    <button class="primary" onclick={openNew}>+ {t('goal.new')}</button>
  </div>
  {#if goals.length}
    <div class="row summary small muted">
      <div class="bar grow ok"><div style="width:{(done / goals.length) * 100}%"></div></div>
      {t('goal.doneOf', { done, total: goals.length })}
    </div>
    <ul class="list">{#each goals as g (g.id)}<GoalItem goal={g} onchange={load} onedit={openEdit} />{/each}</ul>
  {:else}
    <p class="empty">{t('goal.empty')}</p>
  {/if}
</div>

{#if parents.length}
  <div class="card">
    <h2>{t('goal.bigger')}</h2>
    <ul class="list">
      {#each parents as p (p.id)}
        <li>
          <div class="row"><span class="pill">{t('period.' + p.period)}</span> <span class="grow">{p.title}</span>
            <span class="small muted">{Math.round(p.progress * 100)}%</span></div>
          {#if childrenOf(p.id).length}<div class="small muted">↳ {childrenOf(p.id).map((c) => c.title).join(', ')}</div>{/if}
        </li>
      {/each}
    </ul>
  </div>
{/if}

{#if form}
  <Modal title={form.id ? t('goal.edit') : t('goal.new')} onclose={() => (form = null)}>
    <form class="stack" onsubmit={save}>
      <input bind:value={form.title} placeholder={t('goal.titlePh')} required />
      <label class="row"><input type="checkbox" bind:checked={form.measurable} /> {t('goal.measurable')}</label>
      {#if form.measurable}
        <div class="row">
          <label class="field grow">{t('goal.target')}<input type="number" step="any" min="0" bind:value={form.target} required /></label>
          <label class="field grow">{t('goal.unit')}<input bind:value={form.unit} placeholder={t('goal.unitPh')} /></label>
        </div>
      {/if}
      {#if parents.length}
        <label class="field">{t('goal.parent')}
          <select bind:value={form.parent_id}>
            <option value="">—</option>
            {#each parents as p}<option value={p.id}>{t('period.' + p.period)}: {p.title}</option>{/each}
          </select>
        </label>
      {/if}
      <label class="field">{t('note')}<textarea rows="2" bind:value={form.note}></textarea></label>
      <div class="row spread"><span></span><button class="primary">{t('save')}</button></div>
    </form>
  </Modal>
{/if}

<style>
  .head { margin-bottom: 12px; }
  .plabel { margin-left: 6px; }
  .summary { margin: 12px 0 4px; }
</style>
