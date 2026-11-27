<!-- Modal to pick an exercise from the library, filtered by muscle group and text. -->
<script lang="ts">
  import Modal from './Modal.svelte';
  import { get, qs } from '../lib/api';
  import { t, exName } from '../lib/i18n.svelte';

  let { onpick, onclose, initialMuscle = '' }: { onpick: (ex: any) => void; onclose: () => void; initialMuscle?: string } = $props();
  let all = $state<any[]>([]);
  let muscle = $state(initialMuscle);
  let q = $state('');
  get('/gym/exercises').then((r) => (all = r));
  const shown = $derived(all.filter((e) => (!muscle || e.muscle_group === muscle) &&
    (!q || `${e.name} ${e.name_vi}`.toLowerCase().includes(q.toLowerCase()))));
  const groups = $derived([...new Set(all.map((e) => e.muscle_group))]);
</script>

<Modal title={t('gym.pickExercise')} {onclose}>
  <div class="row">
    <!-- svelte-ignore a11y_autofocus -->
    <input bind:value={q} placeholder={t('search')} autofocus />
    <select bind:value={muscle} style="max-width: 150px"><option value="">{t('gym.allMuscles')}</option>{#each groups as g}<option value={g}>{t('muscle.' + g)}</option>{/each}</select>
  </div>
  <ul class="list picks">
    {#each shown as e (e.id)}
      <li><button class="ghost pick" onclick={() => onpick(e)}><span class="grow">{exName(e)}</span><span class="pill">{t('muscle.' + e.muscle_group)}</span></button></li>
    {/each}
  </ul>
</Modal>

<style>
  .picks { margin-top: 8px; max-height: 55vh; overflow: auto; }
  .pick { width: 100%; text-align: left; justify-content: space-between; }
</style>
