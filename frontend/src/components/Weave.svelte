<script lang="ts">
  // A recording drawn as a woven band: mirrored bars like a waveform, coloured
  // in repeating dye groups like a jajim stripe. Purely decorative and
  // deterministic (derived from `seed`), so no audio has to be decoded.
  let { seed = 'nexse', bars = 56, progress = 0, tall = false }: { seed?: string; bars?: number; progress?: number; tall?: boolean } = $props();

  const DYES = ['var(--madder)', 'var(--indigo)', 'var(--ochre)', 'var(--ink-2)'];

  function rng(s: string) {
    let h = 2166136261;
    for (const ch of s) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
    return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909)) >>> 0) / 4294967296;
  }

  const shape = $derived.by(() => {
    const r = rng(seed);
    const out: { h: number; c: string }[] = [];
    let group = 0;
    let left = 0;
    for (let i = 0; i < bars; i++) {
      if (left <= 0) { group = (group + 1 + Math.floor(r() * 2)) % DYES.length; left = 3 + Math.floor(r() * 6); }
      left--;
      const env = Math.sin((Math.PI * (i + 0.5)) / bars) ** 0.6; // softer at the edges
      out.push({ h: 0.18 + env * (0.25 + r() * 0.57), c: DYES[group] });
    }
    return out;
  });
  const H = $derived(tall ? 64 : 36);
</script>

<svg class="weave" viewBox={`0 0 ${bars * 4} ${H}`} preserveAspectRatio="none" aria-hidden="true" style:block-size={`${H}px`}>
  {#each shape as b, i (i)}
    <rect x={i * 4 + 0.5} y={(H - b.h * H) / 2} width="3" height={b.h * H} rx="1.2" fill={b.c} opacity={progress > 0 && i / bars > progress ? 0.3 : 1} />
  {/each}
</svg>

<style>
  .weave { inline-size: 100%; display: block; }
</style>
