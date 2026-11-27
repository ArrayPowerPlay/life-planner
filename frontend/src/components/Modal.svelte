<!-- Simple modal dialog: closes on backdrop click or Escape. -->
<script lang="ts">
  import type { Snippet } from 'svelte';
  let { title, onclose, children }: { title: string; onclose: () => void; children: Snippet } = $props();
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="backdrop" onclick={(e) => e.target === e.currentTarget && onclose()}>
  <div class="dialog" role="dialog" aria-modal="true" aria-label={title}>
    <div class="row spread head">
      <h2>{title}</h2>
      <button class="ghost icon" onclick={onclose} aria-label="close">✕</button>
    </div>
    {@render children()}
  </div>
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: rgba(10, 12, 16, 0.45); z-index: 80; display: grid; place-items: center; padding: 16px; }
  .dialog { background: var(--surface); border-radius: 14px; width: 100%; max-width: 520px; max-height: 90vh; overflow: auto; padding: 16px 18px 18px; }
  .head h2 { margin: 0; }
  .head { margin-bottom: 10px; }
  @media (max-width: 760px) {
    .backdrop { place-items: end stretch; padding: 0; }
    .dialog { border-radius: 16px 16px 0 0; max-height: 88vh; padding-bottom: calc(18px + env(safe-area-inset-bottom)); }
  }
</style>
