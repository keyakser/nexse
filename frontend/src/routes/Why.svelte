<script lang="ts">
  import { t } from '../lib/i18n.svelte';
</script>

<article class="page article">
  <p class="eyebrow">{t('why.eyebrow')}</p>
  <h1 tabindex="-1">{t('why.title')}</h1>
  <p class="lead">{t('why.lead')}</p>
  {#each [1, 2, 3, 4] as n (n)}
    <section>
      <span class="num" aria-hidden="true">{String(n).padStart(2, '0')}</span>
      <div>
        <h2>{t(`why.s${n}_title`)}</h2>
        <p>{t(`why.s${n}_text`)}</p>
      </div>
    </section>
  {/each}
  <aside class="note">
    <h2>{t('why.not_title')}</h2>
    <ul class="ticks">{#each [1, 2, 3] as n (n)}<li>{t(`why.not${n}`)}</li>{/each}</ul>
  </aside>
  <div class="row cta">
    <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
    <a class="btn btn-ghost" href="/about">{t('nav.about')}</a>
  </div>
</article>

<style>
  section { display: grid; grid-template-columns: 4rem 1fr; gap: 1rem; margin-top: 2.5rem; border-top: 1px solid var(--line); padding-top: 1.5rem; }
  .num { font: 600 1.8rem/1 var(--serif); color: var(--madder); }
  section h2 { margin-top: 0; font-size: 1.5rem; }
  section p { color: var(--ink-2); }
  .cta { margin-top: 2.5rem; }
</style>
