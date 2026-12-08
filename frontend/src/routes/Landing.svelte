<script lang="ts">
  import { onMount } from 'svelte';
  import { api, type MapPrompt } from '../lib/api';
  import { config } from '../lib/config.svelte';
  import { pick, t } from '../lib/i18n.svelte';
  import { player, toggle } from '../lib/player.svelte';
  import Weave from '../components/Weave.svelte';

  interface Clip { id: string; audio: string; unit: string; place: string; province: string }
  let sample = $state<{ prompt: MapPrompt | null; recordings: Clip[] } | null>(null);
  let stats = $state<{ recordings?: number; public_districts?: number } | null>(null);
  let board = $state<{ rank: number; display_name: string; count: number }[]>([]);

  onMount(() => {
    void api<typeof sample>('map/highlight').then((r) => (sample = r)).catch(() => (sample = { prompt: null, recordings: [] }));
    void api<typeof stats>('map/stats').then((r) => (stats = r)).catch(() => {});
    void api<{ rows: typeof board }>('community/leaderboard?metric=recordings&period=month').then((r) => (board = r.rows.slice(0, 5))).catch(() => {});
  });

  const steps = [1, 2, 3, 4];
  const promises = ['consent', 'place', 'anon', 'withdraw', 'free', 'open'];
  const faqs = ['who', 'identify', 'account', 'withdraw'];
  function promptText(p: MapPrompt) {
    return p.type === 'read' ? p.text : pick(p.concept_description) || pick(p.meaning) || p.code;
  }
</script>

<div class="landing">
  <!-- 1. Hero -->
  <section class="hero">
    <svg class="contours" viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {#each [0, 1, 2, 3, 4, 5, 6, 7] as i (i)}
        <path d={`M-50 ${330 - i * 34} C 150 ${250 - i * 30}, 260 ${400 - i * 40}, 420 ${300 - i * 32} S 700 ${200 - i * 26}, 860 ${260 - i * 30}`} />
      {/each}
    </svg>
    <div class="hero-inner">
      <div class="hero-copy">
        <p class="eyebrow">{t('home.eyebrow')}</p>
        <h1 tabindex="-1">{t('home.title')}</h1>
        <p class="lead">{t('home.lead')}</p>
        <div class="row cta">
          <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
          <a class="btn btn-ghost" href="/map">{t('home.cta_listen')}</a>
        </div>
        <p class="trust">{t('home.trust')}</p>
      </div>

      <figure class="sample">
        <figcaption>
          <span class="eyebrow">{t('home.sample_eyebrow')}</span>
          {#if sample?.prompt}
            <span class="sample-text" dir="auto">{promptText(sample.prompt)}</span>
          {:else}
            <span class="sample-text">{t('home.sample_empty')}</span>
          {/if}
        </figcaption>
        {#if sample?.recordings.length}
          <ul>
            {#each sample.recordings as c (c.id)}
              {@const on = player.current === c.id && player.playing}
              <li>
                <button class="dot" aria-pressed={on} onclick={() => toggle(c.id, c.audio)}>
                  <span aria-hidden="true">{on ? '❚❚' : '▶'}</span>
                  <span class="sr-only">{on ? t('map.pause') : t('map.play')}: {c.place || c.province}</span>
                </button>
                <div class="where">
                  <span class="strong">{c.place || t('home.somewhere_in', { province: c.province })}</span>
                  {#if c.place}<span class="muted small">{c.province}</span>{/if}
                  <Weave seed={c.id} progress={player.current === c.id ? player.progress : 0} />
                </div>
              </li>
            {/each}
          </ul>
          <a class="small" href="/map">{t('home.sample_more')} →</a>
        {:else}
          <div class="placeholder-weave"><Weave seed="a" tall /><Weave seed="b" tall /><Weave seed="c" tall /></div>
        {/if}
      </figure>
    </div>
  </section>

  {#if stats?.recordings}
    <div class="counts">
      <p><span class="n">{stats.recordings}</span> {t('home.count_recordings')}</p>
      <p><span class="n">{stats.public_districts}</span> {t('home.count_places')}</p>
      <p><span class="n">{config.value?.k_min_contributors ?? 3}+</span> {t('home.count_k')}</p>
    </div>
  {/if}

  <!-- 2. How it works -->
  <section class="band">
    <div class="inner">
      <p class="eyebrow">{t('home.how_eyebrow')}</p>
      <h2>{t('home.how_title')}</h2>
      <ol class="steps">
        {#each steps as n (n)}
          <li>
            <span class="step-n">{n}</span>
            <h3>{t(`home.step${n}_title`)}</h3>
            <p>{t(`home.step${n}_text`)}</p>
          </li>
        {/each}
      </ol>
      <a href="/how-it-works">{t('home.how_more')} →</a>
    </div>
  </section>

  <!-- 3. Why it matters -->
  <section class="why inner">
    <div class="why-head">
      <p class="eyebrow">{t('home.why_eyebrow')}</p>
      <h2>{t('home.why_title')}</h2>
    </div>
    <div class="why-body">
      <p class="big">{t('home.why_lead')}</p>
      <div class="why-cols">
        <div><h3>{t('home.why1_title')}</h3><p>{t('home.why1_text')}</p></div>
        <div><h3>{t('home.why2_title')}</h3><p>{t('home.why2_text')}</p></div>
        <div><h3>{t('home.why3_title')}</h3><p>{t('home.why3_text')}</p></div>
      </div>
      <a href="/why">{t('home.why_more')} →</a>
    </div>
  </section>

  <div class="weave-rule" aria-hidden="true"></div>

  <!-- 4. Promises -->
  <section class="promises inner">
    <p class="eyebrow">{t('home.promise_eyebrow')}</p>
    <h2>{t('home.promise_title')}</h2>
    <dl>
      {#each promises as p, i (p)}
        <div>
          <dt><span class="pn">{String(i + 1).padStart(2, '0')}</span>{t(`home.promise_${p}`)}</dt>
          <dd>{t(`home.promise_${p}_text`, { k: config.value?.k_min_contributors ?? 3 })}</dd>
        </div>
      {/each}
    </dl>
    <a href="/privacy">{t('home.promise_more')} →</a>
  </section>

  <!-- 5. Ways to help -->
  <section class="band">
    <div class="inner">
      <p class="eyebrow">{t('home.help_eyebrow')}</p>
      <h2>{t('home.help_title')}</h2>
      <div class="ways">
        <article>
          <h3>{t('home.help_record')}</h3>
          <p>{t('home.help_record_text')}</p>
          <p class="tag">{t('home.no_account')}</p>
          <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
        </article>
        <article>
          <h3>{t('home.help_check')}</h3>
          <p>{t('home.help_check_text')}</p>
          <p class="tag">{t('home.needs_account')}</p>
          <a class="btn" href="/listen">{t('nav.listen')}</a>
        </article>
        <article>
          <h3>{t('home.help_build')}</h3>
          <p>{t('home.help_build_text')}</p>
          <p class="tag">{t('home.no_account')}</p>
          <a class="btn btn-ghost" href={config.value?.repository_url ?? '/about'} rel="noopener">{t('home.help_build_cta')}</a>
        </article>
      </div>
    </div>
  </section>

  <!-- 6. Community + FAQ -->
  <section class="split inner">
    <div>
      <p class="eyebrow">{t('home.board_eyebrow')}</p>
      <h2>{t('home.board_title')}</h2>
      {#if board.length}
        <ol class="board">
          {#each board as r (r.rank)}
            <li class:top={r.rank <= 3}><span class="rank">{r.rank}</span><span class="name" dir="auto">{r.display_name}</span><span class="count">{r.count}</span></li>
          {/each}
        </ol>
      {:else}
        <p class="muted">{t('home.board_empty')}</p>
      {/if}
      <p class="small muted">{t('home.board_note')}</p>
      <a href="/community">{t('home.board_more')} →</a>
    </div>
    <div>
      <p class="eyebrow">{t('home.faq_eyebrow')}</p>
      <h2>{t('home.faq_title')}</h2>
      <div class="faq-list">
        {#each faqs as f (f)}
          <details><summary>{t(`faq.${f}_q`)}</summary><p>{t(`faq.${f}_a`, { k: config.value?.k_min_contributors ?? 3 })}</p></details>
        {/each}
      </div>
      <a href="/faq">{t('home.faq_more')} →</a>
    </div>
  </section>

  <!-- 7. Open data -->
  <section class="open">
    <div class="inner open-inner">
      <div>
        <p class="eyebrow">{t('home.data_eyebrow')}</p>
        <h2>{t('home.data_title')}</h2>
        <p>{t('home.data_text', { license: config.value?.dataset_license ?? 'CC BY-SA 4.0' })}</p>
      </div>
      <a class="btn btn-light" href="/data">{t('home.data_cta')}</a>
    </div>
  </section>

  <!-- 8. Closing -->
  <section class="closing inner">
    <h2>{t('home.closing_title')}</h2>
    <p class="lead">{t('home.closing_text')}</p>
    <div class="row center">
      <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
      <a class="btn btn-ghost" href="/map">{t('home.cta_listen')}</a>
    </div>
  </section>
</div>

<style>
  .landing { margin-block: -1rem -3rem; }
  .inner { max-width: 72rem; margin-inline: auto; padding-inline: 1.25rem; }
  section { padding-block: clamp(3rem, 7vw, 5.5rem); }

  /* hero */
  .hero { position: relative; overflow: hidden; padding-block: clamp(2.5rem, 6vw, 5rem) clamp(3rem, 7vw, 5.5rem); border-bottom: 1px solid var(--line); }
  .contours { position: absolute; inset: 0; width: 100%; height: 100%; }
  .contours path { fill: none; stroke: var(--paper-3); stroke-width: 1.3; }
  .hero-inner { position: relative; max-width: 72rem; margin-inline: auto; padding-inline: 1.25rem; display: grid; grid-template-columns: 1.15fr 1fr; gap: clamp(2rem, 5vw, 4.5rem); align-items: center; }
  .hero h1 { font-size: clamp(2.4rem, 5.6vw, 4.2rem); line-height: 1.04; letter-spacing: -0.02em; margin-block: 0.3em 0.35em; }
  .cta { margin-top: 1.6rem; }
  .trust { margin-top: 1.2rem; color: var(--muted); font-size: 0.92rem; }
  .sample { margin: 0; background: var(--white); border: 1px solid var(--line); border-radius: var(--radius-lg); padding: 1.4rem 1.5rem; box-shadow: var(--shadow); }
  .sample figcaption { display: grid; gap: 0.4rem; margin-bottom: 1rem; }
  .sample-text { font: 500 1.35rem/1.3 var(--serif); }
  .sample ul { list-style: none; padding: 0; margin: 0 0 1rem; display: grid; gap: 0.9rem; }
  .sample li { display: grid; grid-template-columns: auto 1fr; gap: 0.9rem; align-items: center; }
  .where { display: grid; gap: 0.1rem 0.5rem; grid-template-columns: auto 1fr; align-items: baseline; }
  .where :global(.weave) { grid-column: 1 / -1; margin-top: 0.3rem; }
  .dot { width: 48px; height: 48px; padding: 0; border-radius: 50%; background: var(--madder); border-color: var(--madder); font-size: 0.95rem; }
  .dot[aria-pressed='true'] { background: var(--ink); border-color: var(--ink); }
  .placeholder-weave { display: grid; gap: 0.8rem; opacity: 0.35; }

  .counts { max-width: 72rem; margin: 0 auto; padding: 1.3rem 1.25rem; display: flex; flex-wrap: wrap; gap: 0.5rem 2.5rem; color: var(--muted); }
  .counts p { margin: 0; }
  .counts .n { font: 600 1.6rem var(--serif); color: var(--ink); margin-inline-end: 0.3rem; }

  /* bands */
  .band { background: var(--paper-2); }
  .steps { list-style: none; padding: 0; margin: 2rem 0; display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; counter-reset: s; }
  .steps li { padding: 0 1.4rem 0 0; border-top: 2px solid var(--ink); padding-top: 1rem; }
  .steps li + li { padding-inline-start: 1.4rem; border-inline-start: 1px solid var(--line); }
  .step-n { font: 600 2.6rem/1 var(--serif); color: var(--madder); }
  .steps h3 { margin: 0.6rem 0 0.3rem; }
  .steps p { margin: 0; color: var(--ink-2); }

  .why { display: grid; grid-template-columns: 1fr 2fr; gap: 2rem 4rem; }
  .why h2 { margin-top: 0.3rem; }
  .big { font: 400 clamp(1.3rem, 2.4vw, 1.7rem)/1.4 var(--serif); margin-top: 0; }
  .why-cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5rem; margin-block: 1.5rem; }
  .why-cols h3 { font-size: 1.05rem; font-family: var(--sans); font-weight: 700; }
  .why-cols p { color: var(--ink-2); margin: 0; }

  .promises dl { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0 2.5rem; margin: 2rem 0 1.5rem; }
  .promises dl > div { border-top: 1px solid var(--ink); padding-block: 1rem 1.4rem; }
  .promises dt { font-weight: 700; display: flex; gap: 0.7rem; align-items: baseline; }
  .pn { font: 600 0.9rem var(--serif); color: var(--madder); }
  .promises dd { margin: 0.35rem 0 0; color: var(--ink-2); }

  .ways { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.2rem; margin-top: 2rem; }
  .ways article { background: var(--white); border-radius: var(--radius-lg); padding: 1.5rem; display: flex; flex-direction: column; align-items: flex-start; border: 1px solid var(--line); }
  .ways h3 { margin-top: 0; }
  .ways p { color: var(--ink-2); flex: 1; margin-top: 0; }
  .ways .tag { flex: none; font-size: 0.8rem; font-weight: 600; color: var(--indigo); }

  .split { display: grid; grid-template-columns: 1fr 1fr; gap: 3rem 5rem; }
  .faq-list details { border-bottom: 1px solid var(--line); padding-block: 0.8rem; }
  .faq-list details:first-child { border-top: 2px solid var(--ink); }
  .faq-list summary { cursor: pointer; font-weight: 600; }
  .faq-list p { margin: 0.6rem 0 0; color: var(--ink-2); }
  .split .board { margin-block: 1rem; }
  .split .board li { grid-template-columns: 2.5rem 1fr auto; }

  .open { background: var(--ink); color: var(--paper); }
  .open h2 { color: var(--white); }
  .open .eyebrow { color: var(--ochre); }
  .open-inner { display: flex; gap: 2rem; justify-content: space-between; align-items: center; flex-wrap: wrap; }
  .open-inner > div { max-width: 40rem; }
  .btn-light { background: var(--paper); color: var(--ink); border-color: var(--paper); }
  .btn-light:hover { background: var(--white); color: var(--ink); }

  .closing { text-align: center; }
  .closing .lead { margin-inline: auto; }

  @media (max-width: 860px) {
    .hero-inner, .why, .split { grid-template-columns: 1fr; }
    .steps { grid-template-columns: 1fr 1fr; gap: 1.5rem 0; }
    .steps li:nth-child(3) { padding-inline-start: 0; border-inline-start: 0; }
    .why-cols, .promises dl, .ways { grid-template-columns: 1fr; }
  }
  @media (max-width: 520px) {
    .steps { grid-template-columns: 1fr; }
    .steps li + li { padding-inline-start: 0; border-inline-start: 0; }
  }
</style>
