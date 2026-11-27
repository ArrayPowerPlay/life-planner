<!--
  Workout logger. Shows today's planned day (start button) or the open
  session: one card per exercise with set rows (weight, reps, done tick),
  previous-session hints, a rest timer, plan adherence, and recent history.
-->
<script lang="ts">
  import { get, post, patch, del, qs } from '../../lib/api';
  import { t, exName, shortDate } from '../../lib/i18n.svelte';
  import { notify } from '../../lib/state.svelte';
  import ExercisePicker from '../../components/ExercisePicker.svelte';

  let today = $state<any>(null);
  let session = $state<any>(null);
  let history = $state<any[]>([]);
  let picking = $state(false);
  let swapping = $state<any>(null);
  let rest = $state<{ left: number; total: number } | null>(null);
  let timer: ReturnType<typeof setInterval> | undefined;

  /** Load today's plan, today's session (if any) and recent history. */
  async function load() {
    [today, history] = await Promise.all([get('/gym/today'), get(`/gym/sessions${qs({ limit: 15 })}`)]);
    if (!session || session.date === today.date) session = today.session;
  }
  load();

  /** Open an older session from history. */
  async function open(id: number) { session = await get(`/gym/sessions/${id}`); window.scrollTo(0, 0); }

  /** Start a session for a program day (or a free session when null). */
  async function start(dayId: number | null) {
    try { session = await post('/gym/sessions', { program_day_id: dayId }); load(); }
    catch (err: any) { notify(err.message, true); }
  }

  /** Save reps/weight of a set. */
  async function saveSet(s: any) { await patch(`/gym/sets/${s.id}`, { reps: Number(s.reps) || 0, weight: Number(s.weight) || 0 }); }

  /** Tick a set; starts the rest timer when ticking. */
  async function tick(s: any, restSec: number) {
    s.done = !s.done;
    await patch(`/gym/sets/${s.id}`, { reps: Number(s.reps) || 0, weight: Number(s.weight) || 0, done: s.done });
    if (s.done && restSec) startRest(restSec);
    refresh();
  }

  /** Reload the open session (for adherence numbers). */
  async function refresh() { session = await get(`/gym/sessions/${session.id}`); }

  /** Add a set to an exercise, or a new exercise. */
  async function addSet(exerciseId: number) { session = await post(`/gym/sessions/${session.id}/sets`, { exercise_id: exerciseId }); }

  /** Replace the remaining sets of an exercise with another exercise. */
  async function swap(fromId: number, toId: number) {
    try { session = await post(`/gym/sessions/${session.id}/swap`, { from_exercise_id: fromId, to_exercise_id: toId }); }
    catch (err: any) { notify(err.message, true); }
  }

  async function removeSet(id: number) { await del(`/gym/sets/${id}`); refresh(); }

  /** Mark session finished / reopen it. */
  async function finish() {
    session = await patch(`/gym/sessions/${session.id}`, { finished: !session.finished });
    if (session.finished) notify(t('gym.finished', { p: session.adherence.percent }));
    load();
  }

  async function removeSession() {
    if (!confirm(t('confirmDelete'))) return;
    await del(`/gym/sessions/${session.id}`);
    session = null;
    load();
  }

  /** Countdown between sets; vibrates at the end when supported. */
  function startRest(sec: number) {
    clearInterval(timer);
    rest = { left: sec, total: sec };
    timer = setInterval(() => {
      if (!rest) return clearInterval(timer);
      rest.left -= 1;
      if (rest.left <= 0) { clearInterval(timer); rest = null; navigator.vibrate?.([200, 100, 200]); notify(t('gym.restOver')); }
    }, 1000);
  }
  $effect(() => () => clearInterval(timer));

  const target = (s: any) => s.planned_reps === null ? '' : `${s.planned_reps}${s.planned_reps_max && s.planned_reps_max !== s.planned_reps ? '–' + s.planned_reps_max : ''} × ${s.planned_weight}kg`;
  const onTarget = (s: any) => s.done && s.planned_reps !== null && s.reps >= s.planned_reps && s.weight >= (s.planned_weight ?? 0);
</script>

{#if session}
  <div class="card">
    <div class="row spread wrap">
      <div>
        <h2>{session.program_day_name ?? t('gym.freeSession')}</h2>
        <div class="small muted">{shortDate(session.date)}/{session.date.slice(0, 4)}{session.finished ? ' · ' + t('gym.done') : ''}</div>
      </div>
      <div class="row">
        {#if session.date !== today?.date}<button onclick={() => (session = today.session)}>{t('back')}</button>{/if}
        <button class="danger" onclick={removeSession}>{t('delete')}</button>
        <button class="primary" onclick={finish}>{session.finished ? t('gym.reopen') : t('gym.finish')}</button>
      </div>
    </div>
    {#if session.adherence.planned_sets}
      <div class="row adh small">
        <div class="bar grow" class:ok={session.adherence.percent >= 90}><div style="width:{session.adherence.percent}%"></div></div>
        <span>{t('gym.adherence', { p: session.adherence.percent })}</span>
      </div>
      {#if session.finished && session.adherence.missed_exercises.length}<div class="small warn">{t('gym.missed')}: {session.adherence.missed_exercises.join(', ')}</div>{/if}
      {#if session.finished && session.adherence.extra_exercises.length}<div class="small muted">{t('gym.extra')}: {session.adherence.extra_exercises.join(', ')}</div>{/if}
    {/if}
  </div>

  {#each session.exercises as ex (ex.exercise.id)}
    <div class="card">
      <div class="row spread">
        <h3>{exName(ex.exercise)}</h3>
        <div class="row">
          {#if ex.sets.some((x: any) => !x.done)}<button class="ghost small" onclick={() => (swapping = ex.exercise)} title={t('gym.swapHint')}>⇄ {t('gym.swap')}</button>{/if}
          <span class="pill">{t('muscle.' + ex.exercise.muscle_group)}</span>
        </div>
      </div>
      {#if ex.previous.length}<div class="small muted">{t('gym.last')}: {ex.previous.map((p: any) => `${p.weight}×${p.reps}`).join(', ')}</div>{/if}
      {#if ex.note}<div class="small muted">{ex.note}</div>{/if}
      <table>
        <thead><tr><th>#</th><th>{t('gym.target')}</th><th>kg</th><th>{t('gym.reps')}</th><th></th><th></th></tr></thead>
        <tbody>
          {#each ex.sets as s, i (s.id)}
            <tr class:done={s.done} class:hit={onTarget(s)}>
              <td class="muted">{i + 1}</td>
              <td class="small muted">{target(s) || t('gym.extraSet')}</td>
              <td><input type="number" inputmode="decimal" step="0.5" min="0" bind:value={s.weight} onchange={() => saveSet(s)} aria-label="kg" /></td>
              <td><input type="number" inputmode="numeric" min="0" bind:value={s.reps} onchange={() => saveSet(s)} aria-label={t('gym.reps')} /></td>
              <td><input type="checkbox" checked={s.done} onchange={() => tick(s, ex.rest_sec)} aria-label={t('done')} /></td>
              <td><button class="ghost icon small" onclick={() => removeSet(s.id)} aria-label={t('delete')}>✕</button></td>
            </tr>
          {/each}
        </tbody>
      </table>
      <button class="ghost small" onclick={() => addSet(ex.exercise.id)}>+ {t('gym.addSet')}</button>
    </div>
  {/each}
  <button onclick={() => (picking = true)}>+ {t('gym.addExercise')}</button>
{:else if today}
  <div class="card">
    {#if today.planned_day}
      <h2>{t('gym.todayIs', { name: today.planned_day.name })}</h2>
      <ul class="small muted plan">{#each today.planned_day.exercises as pe}<li>{exName(pe.exercise)} · {pe.sets}×{pe.reps_min}–{pe.reps_max} @ {pe.weight}kg</li>{/each}</ul>
      <button class="primary" onclick={() => start(today.planned_day.id)}>{t('gym.start')}</button>
    {:else if today.rest_day}
      <p>{t('gym.restDay')}</p>
    {:else if !today.program}
      <p>{t('gym.noProgram')}</p><a class="btn primary" href="/gym/program">{t('gym.setup')}</a>
    {/if}
    {#if today.days.length}
      <div class="row wrap other">
        <span class="small muted">{t('gym.orChoose')}:</span>
        {#each today.days as d}<button class="small" onclick={() => start(d.id)}>{d.name}</button>{/each}
      </div>
    {/if}
    <button class="ghost small" onclick={() => start(null)}>+ {t('gym.freeSession')}</button>
  </div>
{/if}

{#if rest}
  <button class="restbar" onclick={() => (rest = null)}>
    ⏱ {t('gym.rest')} {Math.floor(rest.left / 60)}:{String(rest.left % 60).padStart(2, '0')}
    <span class="rb"><span style="width:{(rest.left / rest.total) * 100}%"></span></span>
  </button>
{/if}

{#if history.length}
  <div class="card hist">
    <h2>{t('gym.history')}</h2>
    <ul class="list">
      {#each history as h (h.id)}
        <li><button class="ghost row spread full" onclick={() => open(h.id)}>
          <span>{shortDate(h.date)} · {h.program_day_name ?? t('gym.freeSession')}</span>
          <span class="small muted">{h.done_sets} sets · {Math.round(h.volume_kg)}kg{h.adherence_percent !== null ? ` · ${h.adherence_percent}%` : ''}</span>
        </button></li>
      {/each}
    </ul>
  </div>
{/if}

{#if swapping}
  <ExercisePicker initialMuscle={swapping.muscle_group} onclose={() => (swapping = null)} onpick={(e) => { const from = swapping.id; swapping = null; swap(from, e.id); }} />
{/if}

{#if picking}
  <ExercisePicker onclose={() => (picking = false)} onpick={(e) => { picking = false; addSet(e.id); }} />
{/if}

<style>
  .adh { margin-top: 10px; }
  .warn { color: var(--warn); margin-top: 4px; }
  table { width: 100%; max-width: 620px; border-collapse: collapse; margin-top: 8px; }
  th { font-size: 0.75rem; color: var(--muted); font-weight: 500; text-align: left; padding: 2px 4px; }
  td { padding: 3px 4px; }
  td input[type='number'] { width: 100%; max-width: 80px; padding: 5px 6px; }
  tr.done td { background: var(--surface-2); }
  tr.hit td { background: var(--ok-soft); }
  .plan { padding-left: 18px; }
  .other { margin: 12px 0 6px; }
  .full { width: 100%; text-align: left; }
  .hist { margin-top: 18px; }
  .restbar { position: fixed; right: 16px; bottom: 90px; z-index: 60; background: var(--text); color: var(--surface); border: none;
    padding: 10px 16px; border-radius: 12px; font-weight: 600; flex-direction: column; gap: 6px; }
  .rb { display: block; width: 120px; height: 4px; background: rgba(255, 255, 255, 0.25); border-radius: 9px; overflow: hidden; }
  .rb span { display: block; height: 100%; background: var(--accent); }
  @media (min-width: 761px) { .restbar { bottom: 24px; } }
</style>
