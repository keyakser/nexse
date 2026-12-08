<script lang="ts">
  // Lightweight SVG preview of the province layer for the landing page.
  // Uses the same public, k-anonymous endpoint as the full map.
  import { onMount } from 'svelte';
  import { api } from '../lib/api';
  import { navigate } from '../lib/router.svelte';

  type Ring = number[][];
  interface Feat { id: string; geometry: { type: string; coordinates: Ring[] | Ring[][] }; properties: { name: string; public: boolean; contributors: number; centroid?: number[] } }
  let { pins = [] as string[], label = '' }: { pins?: string[]; label?: string } = $props();
  let feats = $state<Feat[]>([]);
  let hover = $state('');

  onMount(() => void api<{ features: Feat[] }>('map/provinces').then((r) => (feats = r.features)).catch(() => {}));

  const view = $derived.by(() => {
    if (!feats.length) return null;
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    const polys = (f: Feat): Ring[][] => (f.geometry.type === 'Polygon' ? [f.geometry.coordinates as Ring[]] : (f.geometry.coordinates as Ring[][]));
    for (const f of feats) for (const p of polys(f)) for (const [x, y] of p[0]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const k = Math.cos((((y0 + y1) / 2) * Math.PI) / 180);
    const W = 1000, s = W / ((x1 - x0) * k), H = (y1 - y0) * s;
    const pt = (x: number, y: number) => `${((x - x0) * k * s).toFixed(1)},${((y1 - y) * s).toFixed(1)}`;
    const max = Math.max(3, ...feats.map((f) => f.properties.contributors || 0));
    const shapes = feats.map((f) => ({
      id: f.id,
      name: f.properties.name,
      public: f.properties.public,
      t: f.properties.public ? Math.min(1, (f.properties.contributors || 0) / max) : 0,
      d: polys(f).map((p) => p.map((r) => 'M' + r.map(([x, y]) => pt(x, y)).join('L') + 'Z').join('')).join(''),
    }));
    const pinXY = pins.map((id) => feats.find((f) => f.id === id)?.properties.centroid).filter(Boolean).map((c) => pt(c![0], c![1]).split(',').map(Number));
    return { W, H, shapes, pinXY };
  });
</script>

{#if view}
  <svg class="mini" viewBox={`-10 -10 ${view.W + 20} ${view.H + 20}`} role="img" aria-label={label}>
    <defs>
      <linearGradient id="og" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff8a4f" /><stop offset="1" stop-color="#f0440e" /></linearGradient>
    </defs>
    {#each view.shapes as s (s.id)}
      <path d={s.d} class="shape" class:pub={s.public} class:hot={hover === s.id}
        style:fill={s.public ? `color-mix(in srgb, #ff5b1f ${Math.round(35 + s.t * 65)}%, var(--map-low))` : undefined}
        onmouseenter={() => (hover = s.id)} onmouseleave={() => (hover = '')}
        onclick={() => s.public && navigate(`/map?unit=${s.id}`)} role="presentation"><title>{s.name}</title></path>
    {/each}
    {#each view.pinXY as [x, y], i (i)}
      <g transform={`translate(${x} ${y})`} class="pin"><circle r="26" class="halo" /><path d="M0 0c-9-12-15-19-15-27a15 15 0 0 1 30 0c0 8-6 15-15 27z" fill="url(#og)" stroke="#fff" stroke-width="3" /><circle cy="-27" r="5.5" fill="#fff" /></g>
    {/each}
  </svg>
{:else}
  <div class="mini skeleton" aria-hidden="true"></div>
{/if}

<style>
  .mini { width: 100%; height: 100%; display: block; }
  .shape { fill: var(--map-hidden); stroke: var(--white); stroke-width: 1.4; transition: fill 0.15s; }
  .shape.pub { cursor: pointer; }
  .shape.hot { filter: brightness(0.92); }
  .halo { fill: rgba(255, 91, 31, 0.15); }
  .skeleton { min-height: 280px; border-radius: 20px; background: linear-gradient(90deg, var(--paper-2), var(--soft), var(--paper-2)); }
</style>
