<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { config } from '../lib/config.svelte';
  let { kind }: { kind: 'about' | 'privacy' } = $props();
</script>

<section class="container">
  {#if kind === 'about'}
    <h1 tabindex="-1">{t('about.title')}</h1>
    <p>{t('about.body')}</p>
    <p>{t('landing.data', { license: config.value?.dataset_license ?? '' })}</p>
  {:else}
    <h1 tabindex="-1">{t('privacy.title')}</h1>
    <p>
      {t('privacy.summary', { k: config.value?.k_min_contributors ?? 3 })}
      {#if config.value}
        <a href={`${config.value.repository_url}/blob/main/PRIVACY.md`} rel="noopener">PRIVACY.md</a>
      {/if}
    </p>
    <p><a href="/withdraw">{t('withdraw.title')}</a></p>
  {/if}
</section>
