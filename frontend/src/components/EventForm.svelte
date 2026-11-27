<!--
  Create / edit an event (time block). Recurrence is edited with simple
  controls (none / daily / weekdays / weekly on chosen days / monthly /
  yearly) and converted to an RRULE string for the API.
-->
<script lang="ts">
  import Modal from './Modal.svelte';
  import { get, post, put, del } from '../lib/api';
  import { t, weekdays } from '../lib/i18n.svelte';
  import { notify } from '../lib/state.svelte';
  import { weekdayMon0 } from '../lib/dates';

  let { eventId = null, date, occurrenceDate = null, onclose, onsaved }: {
    eventId?: number | null; date: string; occurrenceDate?: string | null; onclose: () => void; onsaved: () => void;
  } = $props();

  const BYDAY = ['MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU'];
  let f = $state({ title: '', note: '', day: date, from: '08:00', to: '09:00', all_day: false, category: 'general',
    repeat: 'none', days: [weekdayMon0(date)] as number[], interval: 1, until: '', remind: '' as string | number });
  let loaded = $state(!eventId);
  let recurring = $state(false);
  let busy = $state(false);

  /** Load an existing event and translate its RRULE into form controls. */
  async function load() {
    const ev = await get(`/events/${eventId}`);
    const r: string = ev.rrule ?? '';
    const parts = Object.fromEntries(r.split(';').filter(Boolean).map((p) => p.split('=')));
    let repeat = 'none';
    let days = [weekdayMon0(ev.start.slice(0, 10))];
    if (parts.FREQ === 'DAILY') repeat = 'daily';
    if (parts.FREQ === 'WEEKLY') {
      days = (parts.BYDAY ?? BYDAY[days[0]]).split(',').map((d: string) => BYDAY.indexOf(d));
      repeat = days.length === 5 && [0, 1, 2, 3, 4].every((d) => days.includes(d)) ? 'weekdays' : 'weekly';
    }
    if (parts.FREQ === 'MONTHLY') repeat = 'monthly';
    if (parts.FREQ === 'YEARLY') repeat = 'yearly';
    recurring = repeat !== 'none';
    f = { title: ev.title, note: ev.note, day: ev.start.slice(0, 10), from: ev.start.slice(11, 16), to: ev.end.slice(11, 16),
      all_day: ev.all_day, category: ev.category, repeat, days, interval: Number(parts.INTERVAL ?? 1),
      until: ev.rrule_until ?? '', remind: ev.remind_before_min ?? '' };
    loaded = true;
  }
  if (eventId) load();

  /** Build the RRULE string from the form. */
  function rrule(): string | null {
    const iv = f.interval > 1 ? `;INTERVAL=${f.interval}` : '';
    switch (f.repeat) {
      case 'daily': return `FREQ=DAILY${iv}`;
      case 'weekdays': return 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR';
      case 'weekly': return `FREQ=WEEKLY${iv};BYDAY=${[...f.days].sort().map((d) => BYDAY[d]).join(',') || BYDAY[weekdayMon0(f.day)]}`;
      case 'monthly': return `FREQ=MONTHLY${iv}`;
      case 'yearly': return 'FREQ=YEARLY';
      default: return null;
    }
  }

  /** Save the event (create or update). */
  async function save(e: Event) {
    e.preventDefault();
    let start = `${f.day}T${f.all_day ? '00:00' : f.from}:00`;
    let end = `${f.day}T${f.all_day ? '00:00' : f.to}:00`;
    if (f.all_day || end <= start) {
      // All-day events and blocks crossing midnight end on the next day.
      const d = new Date(`${f.day}T00:00:00`); d.setDate(d.getDate() + 1);
      const next = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      end = `${next}T${f.all_day ? '00:00' : f.to}:00`;
    }
    const body = { title: f.title.trim(), note: f.note, start, end, all_day: f.all_day, category: f.category,
      rrule: rrule(), rrule_until: f.repeat !== 'none' && f.until ? f.until : null,
      remind_before_min: f.remind === '' ? null : Number(f.remind) };
    busy = true;
    try {
      if (eventId) await put(`/events/${eventId}`, body); else await post('/events', body);
      notify(t('saved'));
      onsaved();
    } catch (err: any) {
      notify(err.message, true);
    } finally { busy = false; }
  }

  /** Delete the whole event or only this occurrence of a series. */
  async function remove(onlyThis: boolean) {
    if (!confirm(t(onlyThis ? 'event.confirmDeleteOne' : 'event.confirmDelete'))) return;
    if (onlyThis) await post(`/events/${eventId}/skip`, { date: occurrenceDate });
    else await del(`/events/${eventId}`);
    onsaved();
  }

  const toggleDay = (d: number) => (f.days = f.days.includes(d) ? f.days.filter((x) => x !== d) : [...f.days, d]);
</script>

<Modal title={eventId ? t('event.edit') : t('event.new')} {onclose}>
  {#if loaded}
    <form class="stack" onsubmit={save}>
      <!-- svelte-ignore a11y_autofocus -->
      <input bind:value={f.title} placeholder={t('event.titlePh')} required autofocus={!eventId} />
      <div class="row">
        <label class="field grow">{t('event.date')}<input type="date" bind:value={f.day} required /></label>
        <label class="row small allday"><input type="checkbox" bind:checked={f.all_day} /> {t('event.allDay')}</label>
      </div>
      {#if !f.all_day}
        <div class="row">
          <label class="field grow">{t('event.from')}<input type="time" bind:value={f.from} required /></label>
          <label class="field grow">{t('event.to')}<input type="time" bind:value={f.to} required /></label>
        </div>
      {/if}
      <div class="row">
        <label class="field grow">{t('event.repeat')}
          <select bind:value={f.repeat}>
            {#each ['none', 'daily', 'weekdays', 'weekly', 'monthly', 'yearly'] as r}<option value={r}>{t('repeat.' + r)}</option>{/each}
          </select>
        </label>
        {#if ['daily', 'weekly', 'monthly'].includes(f.repeat)}
          <label class="field" style="width:90px">{t('event.every')}<input type="number" min="1" max="30" bind:value={f.interval} /></label>
        {/if}
      </div>
      {#if f.repeat === 'weekly'}
        <div class="row wrap">
          {#each weekdays() as w, i}
            <button type="button" class="icon" class:primary={f.days.includes(i)} onclick={() => toggleDay(i)}>{w}</button>
          {/each}
        </div>
      {/if}
      {#if f.repeat !== 'none'}
        <label class="field">{t('event.until')}<input type="date" bind:value={f.until} /></label>
      {/if}
      <div class="row">
        <label class="field grow">{t('event.remind')}
          <select bind:value={f.remind}>
            <option value="">{t('remind.none')}</option>
            {#each [0, 5, 10, 15, 30, 60, 120, 1440] as m}<option value={m}>{t('remind.min', { n: m })}</option>{/each}
          </select>
        </label>
        <label class="field grow">{t('event.category')}
          <select bind:value={f.category}>
            {#each ['general', 'study', 'work', 'health', 'personal'] as c}<option value={c}>{t('cat.' + c)}</option>{/each}
          </select>
        </label>
      </div>
      <label class="field">{t('note')}<textarea rows="2" bind:value={f.note}></textarea></label>
      <div class="row spread wrap">
        <div class="row wrap">
          {#if eventId}
            <button type="button" class="danger" onclick={() => remove(false)}>{t(recurring ? 'event.deleteAll' : 'delete')}</button>
            {#if recurring && occurrenceDate}<button type="button" class="danger" onclick={() => remove(true)}>{t('event.deleteOne')}</button>{/if}
          {/if}
        </div>
        <button class="primary" disabled={busy}>{t('save')}</button>
      </div>
    </form>
  {/if}
</Modal>

<style>
  .allday { margin-top: 18px; white-space: nowrap; }
</style>
