<script lang="ts">
  import { onMount } from 'svelte';
  import { api } from '../lib/api';
  import { config } from '../lib/config.svelte';
  import { t } from '../lib/i18n.svelte';

  interface Rel { version: string; released_on: string; license: string; counts: Record<string, number>; checksum_sha256: string; withdrawals_excluded: number; changelog: string }
  let releases = $state<Rel[] | null>(null);
  onMount(() => void api<{ releases: Rel[] }>('releases').then((r) => (releases = r.releases)).catch(() => (releases = [])));
  const license = $derived(config.value?.dataset_license ?? 'CC BY-SA 4.0');
  const repo = $derived(config.value?.repository_url ?? '');
  const year = new Date().getFullYear();
</script>

<article class="page article">
  <p class="eyebrow">{t('data.eyebrow')}</p>
  <h1 tabindex="-1">{t('data.title')}</h1>
  <p class="lead">{t('data.lead', { license })}</p>

  <div class="two">
    <section class="panel-card">
      <h2>{t('data.in_title')}</h2>
      <ul class="ticks">{#each [1, 2, 3, 4] as n (n)}<li>{t(`data.in${n}`)}</li>{/each}</ul>
    </section>
    <section class="panel-card out">
      <h2>{t('data.out_title')}</h2>
      <ul>{#each [1, 2, 3, 4] as n (n)}<li>{t(`data.out${n}`)}</li>{/each}</ul>
    </section>
  </div>

  <section>
    <h2>{t('data.releases_title')}</h2>
    {#if releases === null}<p>{t('common.loading')}</p>
    {:else if !releases.length}<p class="muted">{t('data.no_releases')}</p>
    {:else}
      <table>
        <thead><tr><th>{t('data.version')}</th><th>{t('data.date')}</th><th>{t('data.recordings')}</th><th>{t('data.license')}</th></tr></thead>
        <tbody>
          {#each releases as r (r.version)}
            <tr>
              <td><a href={`${repo}/releases/tag/${r.version}`} rel="noopener">{r.version}</a></td>
              <td>{r.released_on}</td><td>{r.counts.recordings ?? '—'}</td><td>{r.license}</td>
            </tr>
            {#if r.checksum_sha256}<tr class="sum"><td colspan="4"><code>sha256 {r.checksum_sha256}</code></td></tr>{/if}
          {/each}
        </tbody>
      </table>
    {/if}
    <p class="small muted">{t('data.withdraw_note')}</p>
  </section>

  <section>
    <h2>{t('data.cite_title')}</h2>
    <p>{t('data.cite_text')}</p>
    <pre>Nexşe contributors ({year}). Nexşe: an open voice map of Kurdish varieties. {license}. {repo}</pre>
  </section>

  <section>
    <h2>{t('data.use_title')}</h2>
    <ul class="ticks">{#each [1, 2, 3] as n (n)}<li>{t(`data.use${n}`)}</li>{/each}</ul>
  </section>
</article>

<style>
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 1.2rem; margin-top: 2rem; }
  .two h2 { font-size: 1.25rem; margin-top: 0.2rem; }
  .out ul { padding-inline-start: 1.2rem; }
  .out li::marker { content: '× '; color: var(--madder); font-weight: 700; }
  section { margin-top: 2.5rem; }
  table { width: 100%; border-collapse: collapse; border-top: 2px solid var(--ink); }
  th, td { text-align: start; padding: 0.6rem 0.4rem; border-bottom: 1px solid var(--line); }
  th { font-size: 0.85rem; color: var(--muted); font-weight: 600; }
  .sum td { padding-top: 0; font-size: 0.78rem; color: var(--muted); overflow-wrap: anywhere; }
  pre { white-space: pre-wrap; background: var(--white); border: 1px solid var(--line); border-radius: var(--radius); padding: 1rem; font-size: 0.9rem; }
  @media (max-width: 640px) { .two { grid-template-columns: 1fr; } }
</style>
