<script lang="ts">
  import type { MapPrompt, MapRecording, UnitDetail } from '../lib/api';
  import { pick, t } from '../lib/i18n.svelte';
  import { player, toggle } from '../lib/player.svelte';

  let { detail, compact = false }: { detail: UnitDetail; compact?: boolean } = $props();

  function label(p: MapPrompt) {
    return p.type === 'read' ? p.text : pick(p.concept_description) || pick(p.meaning) || p.code;
  }
  const byPrompt = $derived(
    detail.prompts.map((p) => ({ p, recs: detail.recordings.filter((r) => r.prompt === p.id) })),
  );
  const free = $derived(detail.recordings.filter((r) => r.kind === 'free_speech'));
</script>

{#snippet rec(r: MapRecording)}
  <li class="rec">
    <button class="play" aria-pressed={player.current === r.id} onclick={() => toggle(r.id, r.audio)}>
      {player.current === r.id && player.playing ? '❚❚' : '▶'}
      <span class="sr-only">{player.current === r.id && player.playing ? t('map.pause') : t('map.play')}</span>
    </button>
    <span class="meta">
      {#if r.written_form}<span dir="auto" class="form">{r.written_form}</span>{/if}
      {#if r.transcript && r.transcript !== r.written_form}<span class="muted" dir="auto">{t('map.transcript')}: {r.transcript}</span>{/if}
      {#if r.local_alternative}<span class="badge">{t('map.local_alt')}</span>{/if}
      {#each r.tags as tag (tag)}<span class="badge">{t(`variation.${tag}`)}</span>{/each}
    </span>
  </li>
{/snippet}

{#each byPrompt as { p, recs } (p.id)}
  {#if recs.length}
    <section class="prompt">
      <h3 dir="auto">{label(p)}</h3>
      <ul>{#each recs as r (r.id)}{@render rec(r)}{/each}</ul>
    </section>
  {/if}
{/each}
{#if free.length && !compact}
  <section class="prompt"><h3>{t('map.free_speech')}</h3><ul>{#each free as r (r.id)}{@render rec(r)}{/each}</ul></section>
{/if}
{#if !detail.recordings.length}<p class="muted">{t('map.no_recordings')}</p>{/if}

<style>
  .prompt h3 { font-size: 1rem; margin-block: 1rem 0.3rem; }
  ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.3rem; }
  .rec { display: flex; gap: 0.5rem; align-items: center; }
  .play { min-width: 44px; padding: 0.3rem; }
  .meta { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; }
  .form { font-weight: 600; }
</style>
