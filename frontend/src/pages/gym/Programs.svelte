<!--
  Programs (giáo án): list, activate, and edit. The editor manages days
  (fixed weekday or rotation) and planned exercises with sets, rep range,
  weight and rest time.
-->
<script lang="ts">
  import { get, post, put, del } from '../../lib/api';
  import { t, exName, weekdays } from '../../lib/i18n.svelte';
  import { notify } from '../../lib/state.svelte';
  import ExercisePicker from '../../components/ExercisePicker.svelte';

  let { draft = null, onsaved = null }: { draft?: any; onsaved?: (() => void) | null } = $props();
  let programs = $state<any[]>([]);
  let editing = $state<any>(draft ? structuredClone(draft) : null);
  let pickFor = $state<any>(null);

  async function load() { programs = await get('/gym/programs'); }
  load();

  const blank = () => ({ id: null, name: '', note: '', days_per_week: 3, days: [{ id: null, name: 'A', weekday: null, exercises: [] }] });

  /** Save the program being edited. */
  async function save() {
    const body = {
      ...editing,
      days: editing.days.map((d: any) => ({ ...d, weekday: d.weekday === '' || d.weekday === null ? null : Number(d.weekday),
        exercises: d.exercises.map((e: any) => ({ id: e.id ?? null, exercise_id: e.exercise_id, sets: +e.sets, reps_min: +e.reps_min,
          reps_max: +e.reps_max, weight: +e.weight, rest_sec: +e.rest_sec, note: e.note ?? '' })) })),
    };
    try {
      if (editing.id) await put(`/gym/programs/${editing.id}`, body); else await post('/gym/programs', body);
      notify(t('saved'));
      editing = null;
      load();
      onsaved?.();
    } catch (err: any) { notify(err.message, true); }
  }

  async function activate(p: any) { await post(`/gym/programs/${p.id}/activate`); load(); }
  async function remove(p: any) { if (confirm(t('confirmDelete'))) { await del(`/gym/programs/${p.id}`); load(); } }

  /** Move an item inside an array by `dir` positions. */
  function move(arr: any[], i: number, dir: number) {
    const j = i + dir;
    if (j < 0 || j >= arr.length) return;
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }

  function addExercise(ex: any) {
    pickFor.exercises.push({ id: null, exercise_id: ex.id, exercise: ex, sets: 3, reps_min: 8, reps_max: 12, weight: 0, rest_sec: ex.is_compound ? 150 : 90, note: '' });
    pickFor = null;
  }
  const totalSets = (d: any) => d.exercises.reduce((n: number, e: any) => n + Number(e.sets), 0);
</script>

{#if editing}
  <div class="card stack">
    <div class="row wrap">
      <label class="field grow">{t('gym.programName')}<input bind:value={editing.name} required /></label>
      <label class="field" style="width:130px">{t('gym.daysPerWeek')}<input type="number" min="1" max="7" bind:value={editing.days_per_week} /></label>
    </div>
    <label class="field">{t('note')}<textarea rows="2" bind:value={editing.note}></textarea></label>
    <p class="small muted">{t('gym.weekdayHint')}</p>
  </div>
  {#each editing.days as d, di}
    <div class="card">
      <div class="row wrap">
        <input class="grow dname" bind:value={d.name} aria-label={t('gym.dayName')} />
        <select bind:value={d.weekday} style="width:130px" aria-label={t('gym.weekday')}>
          <option value={null}>{t('gym.rotation')}</option>
          {#each weekdays() as w, i}<option value={i}>{w}</option>{/each}
        </select>
        <button class="ghost icon" onclick={() => move(editing.days, di, -1)} aria-label="up">↑</button>
        <button class="ghost icon" onclick={() => move(editing.days, di, 1)} aria-label="down">↓</button>
        <button class="ghost icon danger" onclick={() => editing.days.splice(di, 1)} aria-label={t('delete')}>✕</button>
      </div>
      <div class="exlist">
        {#each d.exercises as e, ei}
          <div class="exrow">
            <div class="row"><b class="grow small">{exName(e.exercise)}</b>
              <button class="ghost icon small" onclick={() => move(d.exercises, ei, -1)} aria-label="up">↑</button>
              <button class="ghost icon small" onclick={() => move(d.exercises, ei, 1)} aria-label="down">↓</button>
              <button class="ghost icon small" onclick={() => d.exercises.splice(ei, 1)} aria-label={t('delete')}>✕</button></div>
            <div class="nums">
              <label class="field">{t('gym.sets')}<input type="number" min="1" max="20" bind:value={e.sets} /></label>
              <label class="field">{t('gym.repsMin')}<input type="number" min="1" bind:value={e.reps_min} /></label>
              <label class="field">{t('gym.repsMax')}<input type="number" min="1" bind:value={e.reps_max} /></label>
              <label class="field">kg<input type="number" min="0" step="0.5" bind:value={e.weight} /></label>
              <label class="field">{t('gym.restSec')}<input type="number" min="0" step="15" bind:value={e.rest_sec} /></label>
            </div>
          </div>
        {/each}
      </div>
      <div class="row spread"><button class="small" onclick={() => (pickFor = d)}>+ {t('gym.addExercise')}</button>
        <span class="small muted">{t('gym.totalSets', { n: totalSets(d) })}</span></div>
    </div>
  {/each}
  <div class="row wrap">
    <button onclick={() => editing.days.push({ id: null, name: String.fromCharCode(65 + editing.days.length), weekday: null, exercises: [] })}>+ {t('gym.addDay')}</button>
    <span class="grow"></span>
    <button onclick={() => (editing = null)}>{t('cancel')}</button>
    <button class="primary" disabled={!editing.name} onclick={save}>{t('save')}</button>
  </div>
{:else}
  <div class="row spread head"><span class="muted small">{t('gym.programHint')}</span><button class="primary" onclick={() => (editing = blank())}>+ {t('gym.newProgram')}</button></div>
  {#each programs as p (p.id)}
    <div class="card">
      <div class="row spread wrap">
        <div><h2>{p.name} {#if p.active}<span class="pill ok">{t('gym.active')}</span>{/if}</h2>
          <div class="small muted">{t('gym.perWeek', { n: p.days_per_week })} · {p.days.length} {t('gym.daysWord')}</div></div>
        <div class="row">
          {#if !p.active}<button onclick={() => activate(p)}>{t('gym.activate')}</button>{/if}
          <button onclick={() => (editing = structuredClone($state.snapshot(p)))}>{t('edit')}</button>
          <button class="danger" onclick={() => remove(p)}>{t('delete')}</button>
        </div>
      </div>
      {#if p.note}<p class="small muted">{p.note}</p>{/if}
      <div class="days">
        {#each p.days as d}
          <div><b>{d.name}</b>{#if d.weekday !== null}<span class="pill">{weekdays()[d.weekday]}</span>{/if}
            <ul class="small">{#each d.exercises as e}<li>{exName(e.exercise)} <span class="muted">{e.sets}×{e.reps_min}–{e.reps_max} @ {e.weight}kg</span></li>{/each}</ul></div>
        {/each}
      </div>
    </div>
  {:else}
    <p class="empty">{t('gym.noProgram')}</p>
  {/each}
{/if}

{#if pickFor}<ExercisePicker onclose={() => (pickFor = null)} onpick={addExercise} />{/if}

<style>
  .head { margin-bottom: 12px; gap: 8px; }
  .dname { font-weight: 600; }
  .exlist { margin: 8px 0; }
  .exrow { padding: 8px 0; border-bottom: 1px solid var(--border); }
  .nums { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin-top: 4px; }
  .nums input { padding: 5px 6px; }
  .days { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; margin-top: 10px; }
  .days ul { padding-left: 18px; margin: 4px 0; }
  @media (max-width: 500px) { .nums { grid-template-columns: repeat(3, 1fr); } }
</style>
