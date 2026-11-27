<!-- Gym section: tabs for workout logging, programs, progress, library and AI coach. -->
<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { route, navigate } from '../lib/state.svelte';
  import Workout from './gym/Workout.svelte';
  import Programs from './gym/Programs.svelte';
  import Progress from './gym/Progress.svelte';
  import Library from './gym/Library.svelte';
  import Coach from './gym/Coach.svelte';

  const TABS = ['workout', 'program', 'progress', 'library', 'coach'];
  const tab = $derived(TABS.includes(route.path.split('/')[2]) ? route.path.split('/')[2] : 'workout');
</script>

<div class="row spread wrap head">
  <h1>{t('nav.gym')}</h1>
  <div class="tabs">
    {#each TABS as k}<button class:on={tab === k} onclick={() => navigate(k === 'workout' ? '/gym' : `/gym/${k}`)}>{t('gym.tab.' + k)}</button>{/each}
  </div>
</div>

{#if tab === 'program'}<Programs />
{:else if tab === 'progress'}<Progress />
{:else if tab === 'library'}<Library />
{:else if tab === 'coach'}<Coach />
{:else}<Workout />{/if}

<style>.head { margin-bottom: 12px; gap: 10px; }</style>
