<!--
  AI coach (LLM): analyse recent training, draft a new program (saved as a
  normal program after review) and suggest exercises for a muscle. Previous
  answers are stored and listed so they can be re-read for free.
-->
<script lang="ts">
  import { get, post, del, qs } from '../../lib/api';
  import { t, exName } from '../../lib/i18n.svelte';
  import { notify, navigate } from '../../lib/state.svelte';
  import { markdown } from '../../lib/markdown';

  let notes = $state<any[]>([]);
  let busy = $state('');
  let open = $state<any>(null);
  let groups = $state<string[]>([]);
  let exercises = $state<Record<number, any>>({});
  let req = $state({ goal: 'hypertrophy', days_per_week: 3, session_minutes: 60, notes: '' });
  let muscle = $state('chest');

  async function load() { notes = await get('/ai/notes'); }
  load();
  get('/gym/muscle-groups').then((g) => (groups = g));
  get('/gym/exercises').then((list) => (exercises = Object.fromEntries(list.map((e: any) => [e.id, e]))));

  /** Run one AI request and show its answer. */
  async function run(kind: string, path: string, body: unknown = {}) {
    busy = kind;
    try {
      open = await post(path, body);
      load();
    } catch (err: any) {
      notify(err.status === 502 ? t('ai.error', { msg: err.message }) : err.message, true);
    } finally { busy = ''; }
  }

  /** Save an AI program draft as a real (inactive) program. */
  async function saveProgram(p: any) {
    await post('/gym/programs', p);
    notify(t('ai.programSaved'));
    navigate('/gym/program');
  }

  async function remove(n: any) { await del(`/ai/notes/${n.id}`); if (open?.id === n.id) open = null; load(); }
  const kindLabel = (k: string) => t('ai.kind.' + k);
</script>

<div class="grid2">
  <section class="card stack">
    <h2>{t('ai.analyze')}</h2>
    <p class="small muted">{t('ai.analyzeHint')}</p>
    <button class="primary" disabled={!!busy} onclick={() => run('analysis', '/ai/gym/analyze')}>{busy === 'analysis' ? t('ai.thinking') : t('ai.analyzeBtn')}</button>
  </section>

  <section class="card stack">
    <h2>{t('ai.program')}</h2>
    <div class="row">
      <label class="field grow">{t('ai.goal')}<select bind:value={req.goal}>
        {#each ['hypertrophy', 'strength', 'fat loss', 'general fitness'] as g}<option value={g}>{t('goal.type.' + g)}</option>{/each}</select></label>
      <label class="field" style="width:90px">{t('gym.daysPerWeek')}<input type="number" min="1" max="7" bind:value={req.days_per_week} /></label>
      <label class="field" style="width:90px">{t('ai.minutes')}<input type="number" min="20" max="180" step="5" bind:value={req.session_minutes} /></label>
    </div>
    <label class="field">{t('ai.notes')}<textarea rows="2" bind:value={req.notes} placeholder={t('ai.notesPh')}></textarea></label>
    <button class="primary" disabled={!!busy} onclick={() => run('program', '/ai/gym/program', req)}>{busy === 'program' ? t('ai.thinking') : t('ai.programBtn')}</button>
  </section>

  <section class="card stack">
    <h2>{t('ai.exercises')}</h2>
    <div class="row">
      <select bind:value={muscle}>{#each groups as g}<option value={g}>{t('muscle.' + g)}</option>{/each}</select>
      <button class="primary" disabled={!!busy} onclick={() => run('exercises', '/ai/gym/exercises', { muscle })}>{busy === 'exercises' ? t('ai.thinking') : t('ai.ask')}</button>
    </div>
    <p class="small muted">{t('ai.offlineHint')} <a href="/gym/library">{t('gym.tab.library')}</a></p>
  </section>
</div>

{#if open}
  <section class="card answer">
    <div class="row spread"><h2>{kindLabel(open.kind)}</h2><button class="ghost icon" onclick={() => (open = null)} aria-label="close">✕</button></div>
    <div class="small muted">{open.model} · {open.created_at.slice(0, 16).replace('T', ' ')}</div>
    {#if open.kind === 'analysis'}
      <div class="md">{@html markdown(open.content)}</div>
    {:else if open.kind === 'program'}
      {@const p = open.content.program}
      <h3>{p.name}</h3>
      {#if p.note}<p class="small">{p.note}</p>{/if}
      {#each p.days as d}
        <div><b>{d.name}</b><ul class="small">{#each d.exercises as e}<li>{exercises[e.exercise_id] ? exName(exercises[e.exercise_id]) : e.exercise_id} — {e.sets}×{e.reps_min}–{e.reps_max}{e.weight ? ` @ ${e.weight}kg` : ''}</li>{/each}</ul></div>
      {/each}
      {#if open.content.unknown?.length}<p class="small muted">{t('ai.unknown')}: {open.content.unknown.join(', ')}</p>{/if}
      <button class="primary" onclick={() => saveProgram(p)}>{t('ai.saveProgram')}</button>
    {:else}
      <ul class="list">
        {#each open.content.exercises as e}
          <li><b>{e.exercise_id && exercises[e.exercise_id] ? exName(exercises[e.exercise_id]) : e.name}</b> <span class="muted small">{e.sets} × {e.reps}</span>
            <div class="small">{e.why}</div>{#if e.tips}<div class="small muted">💡 {e.tips}</div>{/if}</li>
        {/each}
      </ul>
    {/if}
  </section>
{/if}

{#if notes.length}
  <section class="card">
    <h2>{t('ai.history')}</h2>
    <ul class="list">
      {#each notes as n (n.id)}
        <li class="row"><button class="ghost grow left" onclick={() => (open = n)}>{kindLabel(n.kind)}{n.request?.muscle ? ` · ${t('muscle.' + n.request.muscle)}` : ''}</button>
          <span class="small muted">{n.created_at.slice(0, 10)}</span>
          <button class="ghost icon small" onclick={() => remove(n)} aria-label={t('delete')}>✕</button></li>
      {/each}
    </ul>
  </section>
{/if}

<style>
  .answer { border-color: var(--accent); }
  .answer ul { padding-left: 18px; }
  .left { justify-content: flex-start; text-align: left; }
</style>
