<!-- One goal row: checkbox or progress bar with quick +/- and edit/delete actions. -->
<script lang="ts">
  import { patch, post, del } from '../lib/api';
  import { t } from '../lib/i18n.svelte';
  import { notify } from '../lib/state.svelte';

  let { goal, onchange, onedit = null }: { goal: any; onchange: () => void; onedit?: ((g: any) => void) | null } = $props();
  let amount = $state('');

  /** Toggle a checkbox goal. */
  async function toggle() {
    await patch(`/goals/${goal.id}`, { status: goal.status === 'done' ? 'active' : 'done' });
    onchange();
  }

  /** Add `amount` (can be negative) to a measurable goal. */
  async function add(e: Event) {
    e.preventDefault();
    const n = Number(amount);
    if (!n) return;
    await patch(`/goals/${goal.id}`, { current_value: Math.max(0, goal.current_value + n) });
    amount = '';
    onchange();
  }

  /** Copy the goal to the next period. */
  async function carry() {
    await post(`/goals/${goal.id}/carry-over`);
    notify(t('goal.carried'));
    onchange();
  }

  /** Delete after confirmation. */
  async function remove() {
    if (!confirm(t('confirmDelete'))) return;
    await del(`/goals/${goal.id}`);
    onchange();
  }
  const fmt = (n: number) => (Number.isInteger(n) ? n : n.toFixed(1));
</script>

<li class="goal">
  <div class="row">
    {#if goal.target_value}
      <span class="pct" class:ok={goal.status === 'done'}>{Math.round(goal.progress * 100)}%</span>
    {:else}
      <input type="checkbox" checked={goal.status === 'done'} onchange={toggle} aria-label={t('done')} />
    {/if}
    <span class="grow" class:done-text={goal.status === 'done' && !goal.target_value} class:dropped={goal.status === 'dropped'}>{goal.title}</span>
    {#if onedit}<button class="ghost icon small" onclick={() => onedit(goal)} aria-label={t('edit')}>✎</button>{/if}
    {#if goal.status !== 'done'}<button class="ghost icon small" title={t('goal.carry')} onclick={carry} aria-label={t('goal.carry')}>→</button>{/if}
    <button class="ghost icon small" onclick={remove} aria-label={t('delete')}>✕</button>
  </div>
  {#if goal.target_value}
    <div class="row measure">
      <div class="bar grow" class:ok={goal.status === 'done'}><div style="width:{goal.progress * 100}%"></div></div>
      <span class="small muted">{fmt(goal.current_value)}/{fmt(goal.target_value)} {goal.unit}</span>
      <form class="row" onsubmit={add}>
        <input class="amt" type="number" step="any" bind:value={amount} placeholder="+" aria-label={t('goal.add')} />
      </form>
    </div>
  {/if}
  {#if goal.note}<div class="small muted note">{goal.note}</div>{/if}
</li>

<style>
  .goal { padding: 8px 0; }
  .pct { font-size: 0.78rem; font-weight: 700; color: var(--accent); width: 38px; }
  .pct.ok { color: var(--ok); }
  .measure { margin-top: 4px; padding-left: 46px; }
  .amt { width: 70px; padding: 3px 6px; }
  .note { padding-left: 46px; }
  .dropped { text-decoration: line-through; color: var(--muted); }
</style>
