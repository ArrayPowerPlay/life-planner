<!--
  Progress: this week's sessions and sets per muscle group (vs. the 10–20
  sets guideline), rule-based progression suggestions (apply with one click)
  and estimated 1RM charts per exercise.
-->
<script lang="ts">
  import { get, post, qs } from '../../lib/api';
  import { t, exName, shortDate } from '../../lib/i18n.svelte';
  import { addDays, todayIso } from '../../lib/dates';
  import { notify } from '../../lib/state.svelte';
  import LineChart from '../../components/LineChart.svelte';
  import BodyCard from '../../components/BodyCard.svelte';

  let weekDate = $state(todayIso());
  let week = $state<any>(null);
  let weeks = $state<any[]>([]);
  let prog = $state<any[]>([]);
  let lifts = $state<any[]>([]);
  let selected = $state<number | null>(null);
  let hist = $state<any>(null);

  async function loadWeek() { week = await get(`/gym/weekly${qs({ date: weekDate })}`); }
  $effect(() => { weekDate; loadWeek(); });

  async function load() {
    [weeks, prog, lifts] = await Promise.all([get('/gym/weekly/history?weeks=8'), get('/gym/progression'), get('/gym/lifts')]);
    if (lifts.length && selected === null) selected = lifts[0].exercise.id;
  }
  load();
  $effect(() => { if (selected !== null) get(`/gym/exercises/${selected}/history`).then((h) => (hist = h)); });

  /** Apply one progression suggestion to the program. */
  async function apply(s: any) {
    await post(`/gym/progression/${s.program_exercise_id}/apply`);
    notify(t('saved'));
    load();
  }

  const MAXBAR = 24;
  const muscles = $derived(week ? Object.entries(week.sets_by_muscle as Record<string, number>).sort((a, b) => b[1] - a[1]) : []);
  const flagText = (f: string) => { const [k, v] = f.split(':'); return k === 'missing_sessions' ? t('flag.missing', { n: v }) : t('flag.' + k, { m: t('muscle.' + v) }); };
  const actionClass: Record<string, string> = { increase_weight: 'ok', increase_reps: 'accent', deload: 'bad', repeat: '', no_data: '' };
</script>

<div class="grid2">
  <section class="card">
    <div class="row spread">
      <h2>{t('gym.week')}</h2>
      <div class="row">
        <button class="icon" onclick={() => (weekDate = addDays(weekDate, -7))} aria-label="prev">‹</button>
        <span class="small">{week ? shortDate(week.week_start) : ''}</span>
        <button class="icon" onclick={() => (weekDate = addDays(weekDate, 7))} aria-label="next">›</button>
      </div>
    </div>
    {#if week}
      <div class="stats">
        <div><b>{week.sessions}{week.target_sessions ? '/' + week.target_sessions : ''}</b><span>{t('gym.sessions')}</span></div>
        <div><b>{Math.round(week.volume_kg).toLocaleString()}</b><span>{t('gym.volume')}</span></div>
        <div><b>{week.avg_adherence ?? '—'}{week.avg_adherence !== null ? '%' : ''}</b><span>{t('gym.adherenceShort')}</span></div>
      </div>
      {#each week.flags as f}<div class="pill warn flag">{flagText(f)}</div>{/each}
      <h3 class="mt">{t('gym.setsPerMuscle')}</h3>
      {#if muscles.length}
        {#each muscles as [m, n]}
          <div class="mrow">
            <span class="mname small">{t('muscle.' + m)}</span>
            <div class="mbar">
              <div class="band" style="left:{(10 / MAXBAR) * 100}%;width:{(10 / MAXBAR) * 100}%"></div>
              <div class="fill" class:low={n < 10} class:high={n > 20} style="width:{Math.min(100, (n / MAXBAR) * 100)}%"></div>
            </div>
            <span class="small num">{n}</span>
          </div>
        {/each}
        <p class="small muted">{t('gym.bandHint')}</p>
      {:else}<p class="empty">{t('gym.noData')}</p>{/if}
    {/if}
  </section>

  <section class="card">
    <h2>{t('gym.consistency')}</h2>
    <div class="weeks">
      {#each weeks as w}
        <div class="wcol" title="{shortDate(w.week_start)}: {w.sessions}">
          <div class="wbar" class:ok={w.enough} style="height:{Math.min(100, (w.sessions / Math.max(w.target_sessions, 1, w.sessions)) * 100)}%"></div>
          <span class="small muted">{shortDate(w.week_start)}</span>
        </div>
      {/each}
    </div>
  </section>
</div>

<section class="card">
  <h2>{t('gym.progression')}</h2>
  <p class="small muted">{t('gym.progressionHint')}</p>
  {#if prog.length}
    <ul class="list">
      {#each prog as s (s.program_exercise_id)}
        <li class="row wrap">
          <span class="grow">{s.exercise}</span>
          <span class="small muted">{s.current.sets}×{s.current.reps_min}–{s.current.reps_max} @ {s.current.weight}kg</span>
          <span class="pill {actionClass[s.action]}">{t('action.' + s.action)}{s.action === 'increase_weight' || s.action === 'deload' ? ` → ${s.next.weight}kg` : ''}</span>
          {#if s.action === 'increase_weight' || s.action === 'deload'}<button class="small" onclick={() => apply(s)}>{t('gym.apply')}</button>{/if}
        </li>
      {/each}
    </ul>
  {:else}<p class="empty">{t('gym.noProgram')}</p>{/if}
</section>

<section class="card">
  <div class="row spread wrap">
    <h2>{t('gym.strength')}</h2>
    {#if lifts.length}
      <select bind:value={selected} style="max-width:260px">{#each lifts as l}<option value={l.exercise.id}>{exName(l.exercise)}</option>{/each}</select>
    {/if}
  </div>
  {#if hist && hist.history.length}
    {@const l = lifts.find((x) => x.exercise.id === selected)}
    <div class="stats">
      <div><b>{hist.history[hist.history.length - 1].best_e1rm}kg</b><span>{t('gym.e1rmLast')}</span></div>
      <div><b>{hist.best?.best_e1rm}kg</b><span>{t('gym.e1rmBest')}</span></div>
      {#if l}<div><b>{l.last_e1rm - l.first_e1rm >= 0 ? '+' : ''}{(l.last_e1rm - l.first_e1rm).toFixed(1)}kg</b><span>{t('gym.change')}</span></div>{/if}
    </div>
    <LineChart points={hist.history.map((h: any) => ({ x: h.date, y: h.best_e1rm }))} unit="kg" />
    <p class="small muted">{t('gym.e1rmHint')}</p>
  {:else}<p class="empty">{t('gym.noData')}</p>{/if}
</section>

<BodyCard />

<style>
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 8px 0 12px; }
  .stats div { background: var(--surface-2); border-radius: 10px; padding: 8px 10px; display: flex; flex-direction: column; }
  .stats b { font-size: 1.15rem; }
  .stats span { font-size: 0.75rem; color: var(--muted); }
  .flag { margin: 0 6px 6px 0; }
  .mt { margin-top: 10px; }
  .mrow { display: grid; grid-template-columns: 90px 1fr 34px; align-items: center; gap: 8px; margin: 5px 0; }
  .mname { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mbar { position: relative; height: 10px; background: var(--surface-2); border-radius: 99px; overflow: hidden; }
  .band { position: absolute; top: 0; bottom: 0; background: var(--ok-soft); }
  .fill { position: absolute; left: 0; top: 2px; bottom: 2px; background: var(--ok); border-radius: 99px; }
  .fill.low { background: var(--warn); }
  .fill.high { background: var(--danger); }
  .num { text-align: right; }
  .weeks { display: flex; align-items: flex-end; gap: 6px; height: 160px; padding-top: 10px; }
  .wcol { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%; gap: 4px; min-width: 0; }
  .wbar { width: 100%; max-width: 34px; background: var(--accent); border-radius: 6px 6px 2px 2px; min-height: 3px; }
  .wbar.ok { background: var(--ok); }
  .wcol span { font-size: 0.65rem; }
</style>
