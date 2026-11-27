<!-- Minimal responsive SVG line chart for one numeric series over dates. -->
<script lang="ts">
  let { points, unit = '' }: { points: { x: string; y: number }[]; unit?: string } = $props();
  const W = 600, H = 200, P = { l: 40, r: 12, t: 12, b: 26 };
  const ys = $derived(points.map((p) => p.y));
  const lo = $derived(Math.min(...ys));
  const hi = $derived(Math.max(...ys));
  // Pad the range; a flat series gets a ±5 band so the line sits in the middle.
  const min = $derived(hi === lo ? Math.max(0, lo - 5) : Math.floor(lo * 0.95));
  const max = $derived(hi === lo ? hi + 5 : Math.ceil(hi * 1.05));
  const sx = (i: number) => P.l + (points.length < 2 ? (W - P.l - P.r) / 2 : (i * (W - P.l - P.r)) / (points.length - 1));
  const sy = (v: number) => P.t + (H - P.t - P.b) * (1 - (v - min) / (max - min || 1));
  const path = $derived(points.map((p, i) => `${i ? 'L' : 'M'}${sx(i)},${sy(p.y)}`).join(' '));
  let hover = $state<number | null>(null);
</script>

{#if points.length}
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="chart">
    {#each [0, 0.5, 1] as f}
      {@const v = min + (max - min) * f}
      <line x1={P.l} x2={W - P.r} y1={sy(v)} y2={sy(v)} class="grid" />
      <text x={P.l - 6} y={sy(v) + 4} text-anchor="end" class="lbl">{Math.round(v)}</text>
    {/each}
    <path d={path} class="line" />
    {#each points as p, i}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <circle cx={sx(i)} cy={sy(p.y)} r={hover === i ? 5 : 3} class="dot" onmouseenter={() => (hover = i)} onmouseleave={() => (hover = null)} />
    {/each}
    {#if points.length}
      <text x={sx(0)} y={H - 6} class="lbl">{points[0].x.slice(5)}</text>
      {#if points.length > 1}<text x={sx(points.length - 1)} y={H - 6} text-anchor="end" class="lbl">{points[points.length - 1].x.slice(5)}</text>{/if}
    {/if}
    {#if hover !== null}
      <text x={sx(hover)} y={sy(points[hover].y) - 10} text-anchor="middle" class="tip">{points[hover].y}{unit} · {points[hover].x.slice(5)}</text>
    {/if}
  </svg>
{/if}

<style>
  svg { width: 100%; max-width: 760px; max-height: 260px; height: auto; display: block; }
  .grid { stroke: var(--border); }
  .lbl { fill: var(--muted); font-size: 11px; }
  .line { fill: none; stroke: var(--accent); stroke-width: 2.5; }
  .dot { fill: var(--accent); }
  .tip { fill: var(--text); font-size: 12px; font-weight: 600; }
</style>
