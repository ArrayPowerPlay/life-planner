<!--
  Exercise library: browse by muscle group (rule-based suggestions: compound
  movements first, exercises already in the active program last) and add
  custom exercises.
-->
<script lang="ts">
  import { get, post, del, qs } from '../../lib/api';
  import { t, exName } from '../../lib/i18n.svelte';
  import { notify } from '../../lib/state.svelte';
  import Modal from '../../components/Modal.svelte';

  let groups = $state<string[]>([]);
  let muscle = $state('');
  let q = $state('');
  let list = $state<any[]>([]);
  let inPlan = $state<Set<number>>(new Set());
  let form = $state<any>(null);

  get('/gym/muscle-groups').then((g) => (groups = g));
  get('/gym/programs').then((ps) => {
    const a = ps.find((p: any) => p.active);
    inPlan = new Set(a ? a.days.flatMap((d: any) => d.exercises.map((e: any) => e.exercise_id)) : []);
  });

  async function load() {
    list = muscle && !q ? await get(`/gym/suggest${qs({ muscle })}`) : await get(`/gym/exercises${qs({ muscle: muscle || undefined, q: q || undefined })}`);
  }
  $effect(() => { muscle; q; load(); });

  /** Create a custom exercise. */
  async function save(e: Event) {
    e.preventDefault();
    try {
      await post('/gym/exercises', form);
      form = null;
      notify(t('saved'));
      load();
    } catch (err: any) { notify(err.message, true); }
  }

  async function remove(ex: any) {
    if (!confirm(t('confirmDelete'))) return;
    try { await del(`/gym/exercises/${ex.id}`); load(); } catch (err: any) { notify(err.message, true); }
  }
</script>

<div class="row wrap head">
  <input class="grow" bind:value={q} placeholder={t('search')} style="max-width:280px" />
  <button class="primary" onclick={() => (form = { name: '', name_vi: '', muscle_group: muscle || 'chest', secondary: [], equipment: '', is_compound: false, is_lower_body: false, notes: '' })}>+ {t('gym.newExercise')}</button>
</div>
<div class="row wrap chips">
  <button class="small" class:primary={!muscle} onclick={() => (muscle = '')}>{t('gym.allMuscles')}</button>
  {#each groups as g}<button class="small" class:primary={muscle === g} onclick={() => (muscle = g)}>{t('muscle.' + g)}</button>{/each}
</div>
{#if muscle}<p class="small muted">{t('gym.suggestHint')}</p>{/if}

<div class="card">
  <ul class="list">
    {#each list as e (e.id)}
      <li class="row wrap">
        <span class="grow">{exName(e)}{#if e.name_vi && e.name_vi !== e.name}<span class="muted small"> · {e.name === exName(e) ? e.name_vi : e.name}</span>{/if}</span>
        {#if inPlan.has(e.id)}<span class="pill ok">{t('gym.inPlan')}</span>{/if}
        {#if e.is_compound}<span class="pill accent">{t('gym.compound')}</span>{/if}
        <span class="pill">{t('muscle.' + e.muscle_group)}</span>
        {#if e.equipment}<span class="pill">{t('equip.' + e.equipment)}</span>{/if}
        {#if e.custom}<button class="ghost icon small" onclick={() => remove(e)} aria-label={t('delete')}>✕</button>{/if}
      </li>
    {:else}<li class="empty">—</li>{/each}
  </ul>
</div>

{#if form}
  <Modal title={t('gym.newExercise')} onclose={() => (form = null)}>
    <form class="stack" onsubmit={save}>
      <label class="field">{t('gym.nameEn')}<input bind:value={form.name} required /></label>
      <label class="field">{t('gym.nameVi')}<input bind:value={form.name_vi} /></label>
      <div class="row">
        <label class="field grow">{t('gym.muscle')}<select bind:value={form.muscle_group}>{#each groups as g}<option value={g}>{t('muscle.' + g)}</option>{/each}</select></label>
        <label class="field grow">{t('gym.equipment')}<select bind:value={form.equipment}>
          {#each ['barbell', 'dumbbell', 'machine', 'cable', 'bodyweight', 'other'] as q}<option value={q}>{t('equip.' + q)}</option>{/each}</select></label>
      </div>
      <div class="small muted">{t('gym.secondary')}</div>
      <div class="row wrap">
        {#each groups.filter((g) => g !== form.muscle_group) as g}
          <label class="row small"><input type="checkbox" checked={form.secondary.includes(g)} onchange={() => (form.secondary = form.secondary.includes(g) ? form.secondary.filter((x: string) => x !== g) : [...form.secondary, g])} />{t('muscle.' + g)}</label>
        {/each}
      </div>
      <label class="row"><input type="checkbox" bind:checked={form.is_compound} /> {t('gym.compound')}</label>
      <label class="row"><input type="checkbox" bind:checked={form.is_lower_body} /> {t('gym.lowerBody')}</label>
      <div class="row spread"><span></span><button class="primary">{t('save')}</button></div>
    </form>
  </Modal>
{/if}

<style>
  .head { margin-bottom: 10px; }
  .chips { margin-bottom: 10px; gap: 6px; }
</style>
