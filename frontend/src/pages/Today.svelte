<!--
  "Today" dashboard: today's schedule (tick done), goals of every period,
  today's workout and upcoming important dates.
-->
<script lang="ts">
  import { get, post } from '../lib/api';
  import { t, longDate, shortDate, exName } from '../lib/i18n.svelte';
  import { hhmm } from '../lib/dates';
  import { navigate, notify } from '../lib/state.svelte';
  import GoalItem from '../components/GoalItem.svelte';
  import EventForm from '../components/EventForm.svelte';

  let data = $state<any>(null);
  let editing = $state<{ id: number | null; occ: string | null } | null>(null);

  /** Reload the dashboard. */
  async function load() { data = await get('/today'); }
  load();

  /** Tick/untick an event occurrence. */
  async function toggle(e: any) {
    await post(`/events/${e.event_id}/done`, { date: e.start.slice(0, 10), done: !e.done });
    load();
  }

  /** Start today's planned workout and open the logger. */
  async function startWorkout() {
    try {
      await post('/gym/sessions', { program_day_id: data.gym.planned_day?.id ?? null });
      navigate('/gym');
    } catch (err: any) { notify(err.message, true); }
  }

  const now = $derived(new Date().toTimeString().slice(0, 5));
  const byPeriod = (p: string) => data.goals.filter((g: any) => g.period === p);
</script>

{#if data}
  <header class="hero">
    <h1>{longDate(data.date)}</h1>
    <div class="muted small">{t('today.lunar', { d: data.lunar.day, m: data.lunar.month + (data.lunar.leap ? 'N' : '') })}</div>
  </header>

  {#each data.important_today as x}
    <div class="card banner {x.color}">★ <b>{x.title}</b>{x.years ? ` · ${t('date.years', { n: x.years })}` : ''}{x.note ? ` — ${x.note}` : ''}</div>
  {/each}

  <div class="grid2">
    <section class="card">
      <div class="row spread"><h2>{t('today.schedule')}</h2><button class="icon" onclick={() => (editing = { id: null, occ: null })} aria-label={t('event.new')}>+</button></div>
      {#if data.events.length}
        <ul class="list">
          {#each data.events as e (e.key)}
            <li class="row ev" class:now={!e.all_day && hhmm(e.start) <= now && hhmm(e.end) > now && e.start.slice(0, 10) === data.date}>
              <input type="checkbox" checked={e.done} onchange={() => toggle(e)} aria-label={t('done')} />
              <span class="time muted small">{e.all_day ? t('event.allDay') : `${hhmm(e.start)}–${hhmm(e.end)}`}</span>
              <button class="ghost grow title" class:done-text={e.done} onclick={() => (editing = { id: e.event_id, occ: e.start.slice(0, 10) })}>{e.title}</button>
              {#if e.remind_before_min !== null}<span title={t('event.remind')}>🔔</span>{/if}
            </li>
          {/each}
        </ul>
      {:else}<p class="empty">{t('today.noEvents')}</p>{/if}
    </section>

    <section class="card">
      <h2>{t('today.workout')}</h2>
      {#if data.gym.session}
        {@const s = data.gym.session}
        <p>{s.program_day_name ?? t('gym.freeSession')} · {t('gym.setsDone', { done: s.adherence.done_sets, total: s.exercises.reduce((n: number, x: any) => n + x.sets.length, 0) })}</p>
        <a class="btn" href="/gym">{s.finished ? t('gym.viewSession') : t('gym.continue')}</a>
      {:else if data.gym.planned_day}
        <p><b>{data.gym.planned_day.name}</b></p>
        <ul class="small muted plan">{#each data.gym.planned_day.exercises as pe}<li>{exName(pe.exercise)} · {pe.sets}×{pe.reps_min}{pe.reps_max !== pe.reps_min ? '–' + pe.reps_max : ''}{pe.weight ? ` @ ${pe.weight}kg` : ''}</li>{/each}</ul>
        <button class="primary" onclick={startWorkout}>{t('gym.start')}</button>
      {:else if data.gym.rest_day}
        <p class="empty">{t('gym.restDay')}</p>
      {:else}
        <p class="empty">{t('gym.noProgram')}</p><a class="btn" href="/gym">{t('gym.setup')}</a>
      {/if}
      {#if data.gym_week.target_sessions}
        <div class="small muted wk">{t('gym.weekSessions', { done: data.gym_week.sessions, target: data.gym_week.target_sessions })}</div>
        <div class="bar" class:ok={data.gym_week.enough}><div style="width:{Math.min(100, (data.gym_week.sessions / data.gym_week.target_sessions) * 100)}%"></div></div>
      {/if}
    </section>

    <section class="card">
      <div class="row spread"><h2>{t('nav.goals')}</h2><a href="/goals" class="small">{t('today.manage')}</a></div>
      {#if data.goals.length}
        {#each ['day', 'week', 'month', 'year'] as p}
          {#if byPeriod(p).length}
            <div class="small muted plabel">{t('goal.of.' + p)}</div>
            <ul class="list">{#each byPeriod(p) as g (g.id)}<GoalItem goal={g} onchange={load} />{/each}</ul>
          {/if}
        {/each}
      {:else}<p class="empty">{t('goal.empty')}</p>{/if}
    </section>

    <section class="card">
      <h2>{t('today.upcoming')}</h2>
      {#if data.important_upcoming.length}
        <ul class="list">
          {#each data.important_upcoming.slice(0, 8) as x}
            <li class="row spread"><span>★ {x.title}{x.years ? ` (${t('date.years', { n: x.years })})` : ''}</span>
              <span class="small muted">{shortDate(x.date)}{x.lunar ? ` · ${x.lunar_label} ÂL` : ''}</span></li>
          {/each}
        </ul>
      {:else}<p class="empty">{t('today.noUpcoming')}</p>{/if}
    </section>
  </div>
{/if}

{#if editing}
  <EventForm eventId={editing.id} date={data.date} occurrenceDate={editing.occ} onclose={() => (editing = null)} onsaved={() => { editing = null; load(); }} />
{/if}

<style>
  .hero { margin-bottom: 14px; }
  .hero h1 { margin-bottom: 2px; text-transform: capitalize; }
  .banner { background: var(--accent-soft); border-color: transparent; }
  .banner.warn { background: var(--warn-soft); }
  .banner.ok { background: var(--ok-soft); }
  .banner.bad { background: var(--danger-soft); }
  .ev .time { width: 86px; flex: none; }
  .ev.now { background: var(--accent-soft); border-radius: 8px; padding-left: 6px; }
  .title { text-align: left; padding: 2px 4px; justify-content: flex-start; }
  .plan { padding-left: 18px; margin: 4px 0 12px; }
  .wk { margin: 14px 0 4px; }
  .plabel { margin-top: 8px; text-transform: uppercase; font-size: 0.72rem; letter-spacing: 0.04em; }
</style>
