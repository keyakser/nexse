<script lang="ts">
  import { config } from '../lib/config.svelte';
  import { t } from '../lib/i18n.svelte';
  const k = $derived(config.value?.k_min_contributors ?? 3);
</script>

<article class="page article">
  <p class="eyebrow">{t('how.eyebrow')}</p>
  <h1 tabindex="-1">{t('how.title')}</h1>
  <p class="lead">{t('how.lead')}</p>

  <ol class="timeline">
    {#each [1, 2, 3, 4, 5] as n (n)}
      <li>
        <h2>{t(`how.s${n}_title`)}</h2>
        <p>{t(`how.s${n}_text`, { k })}</p>
      </li>
    {/each}
  </ol>

  <section>
    <h2>{t('how.tips_title')}</h2>
    <div class="two">
      <div class="do">
        <h3>{t('how.do')}</h3>
        <ul class="ticks">{#each [1, 2, 3, 4] as n (n)}<li>{t(`how.do${n}`)}</li>{/each}</ul>
      </div>
      <div class="dont">
        <h3>{t('how.dont')}</h3>
        <ul>{#each [1, 2, 3, 4] as n (n)}<li>{t(`how.dont${n}`)}</li>{/each}</ul>
      </div>
    </div>
  </section>

  <section>
    <h2>{t('how.review_title')}</h2>
    <p>{t('how.review_text')}</p>
    <ul class="ticks">{#each [1, 2, 3] as n (n)}<li>{t(`how.review${n}`)}</li>{/each}</ul>
  </section>

  <div class="row cta">
    <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
    <a class="btn btn-ghost" href="/listen">{t('nav.listen')}</a>
  </div>
</article>

<style>
  .timeline { list-style: none; padding: 0; margin: 2.5rem 0; counter-reset: s; }
  .timeline li { counter-increment: s; position: relative; padding-inline-start: 4rem; padding-bottom: 1.8rem; border-inline-start: 2px solid var(--line); margin-inline-start: 1.2rem; }
  .timeline li:last-child { border-color: transparent; }
  .timeline li::before { content: counter(s); position: absolute; inset-inline-start: -1.3rem; top: -0.2rem; width: 2.5rem; height: 2.5rem; border-radius: 50%; background: var(--madder); color: var(--on-accent); display: grid; place-items: center; font: 600 1.1rem var(--serif); }
  .timeline h2 { font-size: 1.35rem; margin: 0 0 0.3rem; }
  .timeline p { margin: 0; color: var(--ink-2); }
  section { margin-top: 3rem; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
  .two > div { background: var(--white); border: 1px solid var(--line); border-radius: var(--radius-lg); padding: 1rem 1.3rem; }
  .two h3 { margin-top: 0.3rem; }
  .dont ul { padding-inline-start: 1.2rem; }
  .dont li::marker { content: '× '; color: var(--madder); font-weight: 700; }
  .cta { margin-top: 2.5rem; }
  @media (max-width: 640px) { .two { grid-template-columns: 1fr; } }
</style>
