<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { config } from '../lib/config.svelte';
  let { kind }: { kind: 'about' | 'privacy' } = $props();
  const k = $derived(config.value?.k_min_contributors ?? 3);
</script>

<article class="page article">
  {#if kind === 'about'}
    <p class="eyebrow">{t('about.eyebrow')}</p>
    <h1 tabindex="-1">{t('about.title')}</h1>
    <p class="lead">{t('about.body')}</p>
    {#each ['who', 'decide', 'money', 'related'] as s (s)}
      <section><h2>{t(`about.${s}_title`)}</h2><p>{t(`about.${s}_text`, { email: config.value?.contact_email ?? '' })}</p></section>
    {/each}
    <p>{t('landing.data', { license: config.value?.dataset_license ?? '' })}</p>
    {#if config.value}<p><a class="btn btn-ghost" href={config.value.repository_url} rel="noopener">{t('footer.source')}</a></p>{/if}
  {:else}
    <p class="eyebrow">{t('privacy.eyebrow')}</p>
    <h1 tabindex="-1">{t('privacy.title')}</h1>
    <p class="lead">{t('privacy.summary', { k })}</p>
    <dl class="facts">
      {#each ['collect', 'never', 'show', 'keep', 'rights'] as s (s)}
        <div><dt>{t(`privacy.${s}_title`)}</dt><dd>{t(`privacy.${s}_text`, { k })}</dd></div>
      {/each}
    </dl>
    <p class="row">
      <a class="btn" href="/withdraw">{t('withdraw.title')}</a>
      {#if config.value}<a href={`${config.value.repository_url}/blob/main/PRIVACY.md`} rel="noopener">{t('privacy.full')}</a>{/if}
    </p>
  {/if}
</article>

<style>
  section { margin-top: 2rem; border-top: 1px solid var(--line); padding-top: 1rem; }
  section h2 { font-size: 1.35rem; margin-top: 0.2rem; }
  .facts { margin: 2rem 0; }
  .facts div { display: grid; grid-template-columns: 12rem 1fr; gap: 1rem; border-top: 1px solid var(--line); padding-block: 1rem; }
  .facts dt { font-weight: 700; }
  .facts dd { margin: 0; color: var(--ink-2); }
  @media (max-width: 640px) { .facts div { grid-template-columns: 1fr; gap: 0.3rem; } }
</style>
