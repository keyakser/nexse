<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { config } from '../lib/config.svelte';
</script>

<section class="container">
  <h1 tabindex="-1">{t('app.name')}</h1>
  <p class="lead">{t('app.tagline')}</p>
  <p>{t('landing.intro')}</p>
  <div class="row">
    <a class="button" href="/contribute">{t('landing.start')}</a>
    <a class="button secondary" href="/map">{t('landing.listen')}</a>
  </div>

  <h2>{t('landing.principles.title')}</h2>
  <ul class="promises">
    <li class="card">{t('landing.principles.consent')}</li>
    <li class="card">{t('landing.principles.unpaid')}</li>
    <li class="card">{t('landing.principles.withdraw')}</li>
  </ul>
  <p class="muted">{t('landing.data', { license: config.value?.dataset_license ?? '' })}</p>
</section>

<style>
  .lead { font-size: 1.25rem; color: var(--muted); }
  .promises { list-style: none; padding: 0; display: grid; gap: 0.7rem; }
</style>
