<script lang="ts">
  import { tick } from 'svelte';
  import { config } from '../lib/config.svelte';
  import { t } from '../lib/i18n.svelte';
  import { route } from '../lib/router.svelte';

  const GROUPS: [string, string[]][] = [
    ['project', ['who', 'varieties', 'fixed', 'funding']],
    ['recording', ['account', 'quality', 'missing_place', 'rejected']],
    ['privacy', ['identify', 'stored', 'withdraw', 'ai']],
    ['community', ['review', 'board']],
  ];
  const vars = $derived({
    k: config.value?.k_min_contributors ?? 3,
    email: config.value?.contact_email ?? '',
    license: config.value?.dataset_license ?? '',
  });

  $effect(() => {
    const id = route.hash.slice(1);
    if (!id) return;
    void tick().then(() => {
      const el = document.getElementById(id);
      if (el instanceof HTMLDetailsElement) el.open = true;
      el?.scrollIntoView({ block: 'start' });
    });
  });
</script>

<article class="page article">
  <p class="eyebrow">{t('faq.eyebrow')}</p>
  <h1 tabindex="-1">{t('faq.title')}</h1>
  <nav class="toc" aria-label={t('faq.title')}>
    {#each GROUPS as [g] (g)}<a href={`#${g}`}>{t(`faq.g_${g}`)}</a>{/each}
    <a href="#community-rules">{t('faq.rules_title')}</a>
  </nav>

  {#each GROUPS as [g, qs] (g)}
    <section id={g}>
      <h2>{t(`faq.g_${g}`)}</h2>
      {#each qs as q (q)}
        <details id={q}>
          <summary>{t(`faq.${q}_q`)}</summary>
          <p>{t(`faq.${q}_a`, vars)}</p>
        </details>
      {/each}
    </section>
  {/each}

  <section id="community-rules" class="rules">
    <h2>{t('faq.rules_title')}</h2>
    <p>{t('faq.rules_intro')}</p>
    <ol>{#each [1, 2, 3, 4, 5, 6] as n (n)}<li>{t(`faq.rule${n}`)}</li>{/each}</ol>
  </section>

  <aside class="note">
    <h2>{t('faq.more_title')}</h2>
    <p>{t('faq.more_text', vars)}</p>
  </aside>
</article>

<style>
  .toc { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-block: 1.5rem 1rem; }
  .toc a { text-decoration: none; border: 1.5px solid var(--line); border-radius: 999px; padding: 0.3rem 0.9rem; color: var(--ink); background: var(--white); }
  .toc a:hover { border-color: var(--madder); }
  section { margin-top: 2.5rem; scroll-margin-top: 1rem; }
  section h2 { border-bottom: 2px solid var(--ink); padding-bottom: 0.4rem; }
  details { border-bottom: 1px solid var(--line); padding-block: 0.9rem; scroll-margin-top: 1rem; }
  summary { cursor: pointer; font-weight: 600; font-size: 1.05rem; list-style: none; display: flex; justify-content: space-between; gap: 1rem; }
  summary::-webkit-details-marker { display: none; }
  summary::after { content: '+'; font: 400 1.4rem/1 var(--serif); color: var(--madder); }
  details[open] summary::after { content: '−'; }
  details p { margin: 0.6rem 0 0; color: var(--ink-2); }
  .rules { background: var(--white); border: 1px solid var(--line); border-radius: var(--radius-lg); padding: 1.3rem 1.5rem; }
  .rules h2 { border: 0; padding: 0; margin-top: 0.2rem; }
  .rules li { margin-block: 0.4rem; }
</style>
