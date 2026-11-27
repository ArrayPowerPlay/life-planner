<!--
  Calendar page with day / week / month / year views. Shows event
  occurrences, important dates and lunar dates. Click a free slot/day to add
  an event, click an item to edit it.
-->
<script lang="ts">
  import { get, post, qs } from '../lib/api';
  import { t, weekdays, monthName, longDate, shortDate } from '../lib/i18n.svelte';
  import { addDays, addMonths, weekStart, monthStart, monthEnd, todayIso, hhmm, parse, iso } from '../lib/dates';
  import EventForm from '../components/EventForm.svelte';
  import DateForm from '../components/DateForm.svelte';

  type View = 'day' | 'week' | 'month' | 'year';
  const saved = (() => { try { return localStorage.getItem('calView') as View | null; } catch { return null; } })();
  let view = $state<View>(saved ?? 'week');
  let cursor = $state(todayIso());
  let events = $state<any[]>([]);
  let dates = $state<any[]>([]);
  let lunar = $state<Record<string, string>>({});
  let editing = $state<{ id: number | null; date: string; occ: string | null } | null>(null);
  let editingDate = $state<{ item: any; date: string } | null>(null);
  const today = todayIso();

  /** First and last day shown by the current view. */
  const range = $derived.by(() => {
    if (view === 'day') return [cursor, cursor];
    if (view === 'week') { const s = weekStart(cursor); return [s, addDays(s, 6)]; }
    if (view === 'month') { const s = weekStart(monthStart(cursor)); const e = addDays(weekStart(monthEnd(cursor)), 6); return [s, e]; }
    const y = cursor.slice(0, 4); return [`${y}-01-01`, `${y}-12-31`];
  });

  /** Reload everything in the visible range. */
  async function load() {
    const [s, e] = range;
    const p = qs({ start: s, end: e });
    [events, dates, lunar] = await Promise.all([
      get(`/events${p}`), get(`/important-dates/occurrences${p}`), view === 'year' ? Promise.resolve({}) : get(`/lunar${p}`),
    ]);
  }
  $effect(() => { range; load(); });
  $effect(() => { try { localStorage.setItem('calView', view); } catch { /* ignore */ } });

  /** Move the cursor one view-length back/forward. */
  function step(n: number) {
    cursor = view === 'day' ? addDays(cursor, n) : view === 'week' ? addDays(cursor, 7 * n) : view === 'month' ? addMonths(cursor, n) : addMonths(cursor, 12 * n);
  }

  const days = $derived.by(() => { const out: string[] = []; for (let d = range[0]; d <= range[1]; d = addDays(d, 1)) out.push(d); return out; });
  const eventsOn = (d: string) => events.filter((e) => e.start.slice(0, 10) === d || (e.start.slice(0, 10) < d && e.end.slice(0, 10) > d));
  const datesOn = (d: string) => dates.filter((x) => x.date === d);

  const title = $derived.by(() => {
    if (view === 'day') return longDate(cursor);
    if (view === 'week') return `${shortDate(range[0])} – ${shortDate(range[1])}/${range[1].slice(0, 4)}`;
    if (view === 'month') return `${monthName(parse(cursor).getMonth())} ${cursor.slice(0, 4)}`;
    return cursor.slice(0, 4);
  });

  /** Tick/untick an occurrence. */
  async function toggle(e: any) {
    await post(`/events/${e.event_id}/done`, { date: e.start.slice(0, 10), done: !e.done });
    load();
  }

  const HOUR_PX = 44;
  /** Vertical position/height of a timed event within a day column. */
  function box(e: any, d: string) {
    const s = e.start.slice(0, 10) < d ? 0 : +e.start.slice(11, 13) * 60 + +e.start.slice(14, 16);
    const en = e.end.slice(0, 10) > d ? 24 * 60 : +e.end.slice(11, 13) * 60 + +e.end.slice(14, 16);
    return `top:${(s / 60) * HOUR_PX}px;height:${Math.max(((en - s) / 60) * HOUR_PX, 20)}px`;
  }

  /** Build the 6x7 grid for a mini month in the year view. */
  function monthGrid(m: number): (string | null)[] {
    const first = new Date(+cursor.slice(0, 4), m, 1);
    const lead = (first.getDay() + 6) % 7;
    const len = new Date(+cursor.slice(0, 4), m + 1, 0).getDate();
    const cells: (string | null)[] = Array(lead).fill(null);
    for (let i = 1; i <= len; i++) cells.push(iso(new Date(+cursor.slice(0, 4), m, i)));
    return cells;
  }

  let scroller = $state<HTMLElement>();
  $effect(() => { if (scroller && (view === 'day' || view === 'week')) scroller.scrollTop = 7 * HOUR_PX; });
</script>

<div class="row spread wrap head">
  <div class="row">
    <button class="icon" onclick={() => step(-1)} aria-label="prev">‹</button>
    <button onclick={() => (cursor = todayIso())}>{t('cal.today')}</button>
    <button class="icon" onclick={() => step(1)} aria-label="next">›</button>
    <h1 class="title">{title}</h1>
  </div>
  <div class="row">
    <div class="tabs">
      {#each ['day', 'week', 'month', 'year'] as v}<button class:on={view === v} onclick={() => (view = v as View)}>{t('cal.' + v)}</button>{/each}
    </div>
  </div>
</div>
<div class="row wrap actions">
  <button class="primary" onclick={() => (editing = { id: null, date: view === 'day' ? cursor : today, occ: null })}>+ {t('event.new')}</button>
  <button onclick={() => (editingDate = { item: null, date: view === 'day' ? cursor : today })}>+ {t('date.new')}</button>
</div>

{#if view === 'day' || view === 'week'}
  {@const cols = view === 'day' ? [cursor] : days}
  <div class="card timegrid">
    <div class="tg-head" style="grid-template-columns: 44px repeat({cols.length}, 1fr)">
      <div></div>
      {#each cols as d, i}
        <div class="colhead" class:today={d === today}>
          <button class="ghost dayname" onclick={() => { cursor = d; view = 'day'; }}><span>{weekdays()[(parse(d).getDay() + 6) % 7]}</span> <b>{+d.slice(8)}</b></button>
          <span class="lunar">{lunar[d] ?? ''}</span>
          {#each datesOn(d) as x}<button class="pill {x.color} chip" onclick={() => (editingDate = { item: { ...x, date: x.date }, date: x.date })}>★ {x.title}</button>{/each}
          {#each eventsOn(d).filter((e) => e.all_day) as e}<button class="pill accent chip" onclick={() => (editing = { id: e.event_id, date: d, occ: e.start.slice(0, 10) })}>{e.title}</button>{/each}
        </div>
      {/each}
    </div>
    <div class="tg-body" bind:this={scroller}>
      <div class="tg-inner" style="grid-template-columns: 44px repeat({cols.length}, 1fr); height:{24 * HOUR_PX}px">
        <div class="hours">{#each Array(24) as _, h}<div style="height:{HOUR_PX}px">{h}:00</div>{/each}</div>
        {#each cols as d}
          <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
          <div class="daycol" onclick={(ev) => { if (ev.target === ev.currentTarget) editing = { id: null, date: d, occ: null }; }}>
            {#each Array(24) as _, h}<div class="hline" style="top:{h * HOUR_PX}px"></div>{/each}
            {#each eventsOn(d).filter((e) => !e.all_day) as e}
              <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
              <div class="ev cat-{e.category}" class:done={e.done} style={box(e, d)} onclick={() => (editing = { id: e.event_id, date: d, occ: e.start.slice(0, 10) })}>
                <div class="row ev-top">
                  <input type="checkbox" checked={e.done} onclick={(ev) => { ev.stopPropagation(); toggle(e); }} aria-label={t('done')} />
                  <span class="grow ev-title">{e.title}</span>
                </div>
                <div class="ev-time">{hhmm(e.start)}–{hhmm(e.end)}{e.recurring ? ' ↻' : ''}{e.remind_before_min !== null ? ' 🔔' : ''}</div>
              </div>
            {/each}
          </div>
        {/each}
      </div>
    </div>
  </div>
{:else if view === 'month'}
  <div class="card month">
    {#each weekdays() as w}<div class="wd">{w}</div>{/each}
    {#each days as d}
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <div class="cell" class:other={d.slice(5, 7) !== cursor.slice(5, 7)} class:today={d === today} onclick={(ev) => { if (ev.target === ev.currentTarget) { cursor = d; view = 'day'; } }}>
        <div class="row spread num"><b>{+d.slice(8)}</b><span class="lunar" class:key={/^(1|15)\//.test(lunar[d] ?? '')}>{lunar[d] ?? ''}</span></div>
        {#each datesOn(d) as x}<button class="pill {x.color} chip" onclick={() => (editingDate = { item: x, date: x.date })}>★ {x.title}</button>{/each}
        {#each eventsOn(d).slice(0, 4) as e}
          <button class="item" class:done-text={e.done} onclick={() => (editing = { id: e.event_id, date: d, occ: e.start.slice(0, 10) })}>
            {#if !e.all_day}<span class="muted itime">{hhmm(e.start)}</span>{/if} {e.title}
          </button>
        {/each}
        {#if eventsOn(d).length > 4}<span class="muted small">+{eventsOn(d).length - 4}</span>{/if}
      </div>
    {/each}
  </div>
{:else}
  <div class="year">
    {#each Array(12) as _, m}
      <div class="card mini">
        <button class="ghost mtitle" onclick={() => { cursor = `${cursor.slice(0, 4)}-${String(m + 1).padStart(2, '0')}-01`; view = 'month'; }}>{monthName(m)}</button>
        <div class="minigrid">
          {#each weekdays() as w}<span class="muted">{w.slice(0, 2)}</span>{/each}
          {#each monthGrid(m) as d}
            {#if d}
              <button class="ghost md" class:today={d === today} class:has={eventsOn(d).length > 0} class:imp={datesOn(d).length > 0}
                title={datesOn(d).map((x) => x.title).join(', ')} onclick={() => { cursor = d; view = 'day'; }}>{+d.slice(8)}</button>
            {:else}<span></span>{/if}
          {/each}
        </div>
      </div>
    {/each}
  </div>
  {#if dates.length}
    <div class="card">
      <h2>{t('date.list')}</h2>
      <ul class="list">
        {#each dates as x}
          <li class="row spread"><button class="ghost" onclick={() => (editingDate = { item: x, date: x.date })}>★ {x.title}</button>
            <span class="muted small">{shortDate(x.date)}{x.lunar ? ` (${x.lunar_label} ÂL)` : ''}</span></li>
        {/each}
      </ul>
    </div>
  {/if}
{/if}

{#if editing}
  <EventForm eventId={editing.id} date={editing.date} occurrenceDate={editing.occ} onclose={() => (editing = null)} onsaved={() => { editing = null; load(); }} />
{/if}
{#if editingDate}
  <DateForm item={editingDate.item ? { ...editingDate.item, date: editingDate.item.original_date ?? editingDate.item.date } : null}
    date={editingDate.date} onclose={() => (editingDate = null)} onsaved={() => { editingDate = null; load(); }} />
{/if}

<style>
  .head { margin-bottom: 10px; gap: 10px; }
  .title { margin: 0 0 0 6px; font-size: 1.2rem; }
  .actions { margin-bottom: 12px; }
  .timegrid { padding: 0; overflow: hidden; }
  .tg-head { display: grid; border-bottom: 1px solid var(--border); }
  .colhead { padding: 6px 4px; text-align: center; display: flex; flex-direction: column; gap: 3px; align-items: center; min-width: 0; }
  .colhead.today .dayname { color: var(--accent); }
  .dayname { padding: 2px 4px; }
  .lunar { font-size: 0.7rem; color: var(--muted); }
  .chip { border: none; cursor: pointer; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tg-body { max-height: 62vh; overflow-y: auto; }
  .tg-inner { display: grid; position: relative; }
  .hours div { font-size: 0.7rem; color: var(--muted); text-align: right; padding-right: 6px; transform: translateY(-7px); }
  .daycol { position: relative; border-left: 1px solid var(--border); cursor: copy; }
  .hline { position: absolute; left: 0; right: 0; border-top: 1px solid var(--border); opacity: 0.6; pointer-events: none; }
  .ev { position: absolute; left: 3px; right: 3px; background: var(--accent-soft); border-left: 3px solid var(--accent); border-radius: 6px;
    padding: 3px 5px; font-size: 0.78rem; overflow: hidden; cursor: pointer; }
  .ev.cat-study { background: var(--warn-soft); border-color: var(--warn); }
  .ev.cat-health { background: var(--ok-soft); border-color: var(--ok); }
  .ev.cat-work { background: var(--surface-2); border-color: var(--muted); }
  .ev.cat-personal { background: var(--danger-soft); border-color: var(--danger); }
  .ev.done { opacity: 0.55; }
  .ev.done .ev-title { text-decoration: line-through; }
  .ev-top { gap: 4px; }
  .ev-top input { width: 14px; height: 14px; }
  .ev-title { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .ev-time { color: var(--muted); font-size: 0.7rem; }
  .month { display: grid; grid-template-columns: repeat(7, 1fr); padding: 0; overflow: hidden; }
  .wd { text-align: center; font-size: 0.8rem; color: var(--muted); padding: 6px 0; border-bottom: 1px solid var(--border); }
  .cell { min-height: 92px; border-right: 1px solid var(--border); border-bottom: 1px solid var(--border); padding: 4px; display: flex; flex-direction: column; gap: 2px; min-width: 0; cursor: pointer; }
  .cell:nth-child(7n) { border-right: none; }
  .cell.other { background: var(--surface-2); opacity: 0.6; }
  .cell.today .num b { background: var(--accent); color: #fff; border-radius: 99px; padding: 0 6px; }
  .num { font-size: 0.85rem; pointer-events: none; }
  .item { border: none; background: none; padding: 0; font-size: 0.75rem; text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; width: 100%; }
  .year { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }
  .mini { margin: 0; padding: 10px; }
  .mtitle { font-weight: 600; padding: 2px 4px; margin-bottom: 4px; }
  .minigrid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; text-align: center; font-size: 0.72rem; }
  .md { padding: 3px 0; font-size: 0.75rem; justify-content: center; border-radius: 6px; }
  .md.has { background: var(--accent-soft); }
  .md.imp { background: var(--warn-soft); color: var(--warn); font-weight: 700; }
  .md.today { outline: 2px solid var(--accent); }
  .head button { white-space: nowrap; }
  @media (max-width: 760px) {
    .title { font-size: 1rem; }
    .cell { min-height: 64px; padding: 2px; }
    .cell .lunar { display: none; }
    .cell .lunar.key { display: inline; font-size: 0.6rem; }
    .itime { display: none; }
    .dayname { flex-direction: column; gap: 0; font-size: 0.8rem; }
    .colhead .lunar { font-size: 0.6rem; }
    .ev { left: 1px; right: 1px; padding: 2px 3px; font-size: 0.68rem; }
    .ev-top input, .ev-time { display: none; }
    .ev-title { white-space: normal; word-break: break-word; }
    .item { font-size: 0.68rem; }
    .chip { font-size: 0.62rem; }
  }
</style>
