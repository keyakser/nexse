<script lang="ts">
  import { onMount } from 'svelte';
  import { api, type MapPrompt } from '../lib/api';
  import { config } from '../lib/config.svelte';
  import { i18n, pick, placeName, t } from '../lib/i18n.svelte';
  import { navigate } from '../lib/router.svelte';
  import { player, toggle } from '../lib/player.svelte';
  import Weave from '../components/Weave.svelte';
  import Icon from '../components/Icon.svelte';
  import MiniMap from '../components/MiniMap.svelte';

  interface Clip { id: string; audio: string; unit: string; place: string; province: string; place_names?: Record<string, string>; province_names?: Record<string, string> }
  let sample = $state<{ prompt: MapPrompt | null; recordings: Clip[] } | null>(null);
  let stats = $state<{ recordings?: number; public_districts?: number } | null>(null);
  let board = $state<{ rank: number; display_name: string; count: number }[]>([]);
  let ask = $state('');

  onMount(() => {
    void api<typeof sample>('map/highlight').then((r) => (sample = r)).catch(() => (sample = { prompt: null, recordings: [] }));
    void api<typeof stats>('map/stats').then((r) => (stats = r)).catch(() => {});
    void api<{ rows: typeof board }>('community/leaderboard?metric=recordings&period=month').then((r) => (board = r.rows.slice(0, 5))).catch(() => {});
  });

  const k = $derived(config.value?.k_min_contributors ?? 3);
  const cards = $derived([
    { icon: 'wave', label: t('home.stat_recordings'), value: stats?.recordings ?? '—', sub: t('home.stat_recordings_sub'), href: '/map' },
    { icon: 'pin', label: t('home.stat_places'), value: stats?.public_districts ?? '—', sub: t('home.stat_places_sub'), href: '/map' },
    { icon: 'shield', label: t('home.stat_k'), value: `${k}+`, sub: t('home.stat_k_sub'), href: '/privacy', warm: true },
    { icon: 'clock', label: t('home.stat_time'), value: '~5 min', sub: t('home.stat_time_sub'), href: '/contribute', warm: true },
  ]);
  const steps = [1, 2, 3, 4];
  const promises: [string, string][] = [['consent', 'check'], ['place', 'pin'], ['anon', 'user'], ['withdraw', 'undo'], ['free', 'lock'], ['open', 'code']];
  const faqs = ['who', 'identify', 'account', 'withdraw'];
  const pins = $derived([...new Set((sample?.recordings ?? []).map((c) => c.unit.split('.').slice(0, 2).join('.')))]);

  function promptText(p: MapPrompt) {
    return p.type === 'read' ? p.text : pick(p.concept_description) || pick(p.meaning) || p.code;
  }
  function search(e: SubmitEvent) {
    e.preventDefault();
    if (ask.trim()) navigate(`/map?q=${encodeURIComponent(ask.trim())}`);
  }
</script>

<div class="landing">
  <!-- Heading row -->
  <section class="head">
    <div class="title-block">
      <div class="title-line">
        <span class="big-o">{t('app.name')}</span>
        <span class="arrow" aria-hidden="true"></span>
        <h1 tabindex="-1">{t('home.headline')}</h1>
      </div>
      <p class="lead">{t('home.lead')}</p>
      <div class="row cta">
        <a class="btn btn-primary" href="/contribute"><Icon name="mic" size={18} />{t('home.cta_record')}</a>
        <a class="btn btn-ghost" href="/map"><Icon name="map" size={18} />{t('home.cta_listen')}</a>
      </div>
      <p class="trust"><Icon name="check" size={16} />{t('home.trust')}</p>
    </div>
  </section>

  <!-- Bento -->
  <div class="bento">
    <div class="col-left">
      <div class="stats">
        {#each cards as c (c.label)}
          <a class="stat-card" class:warm={c.warm} href={c.href}>
            <span class="row-between"><span class="tile"><Icon name={c.icon} /></span><span class="tile go"><Icon name="arrow" size={18} /></span></span>
            <span class="sc-label">{c.label}</span>
            <span class="sc-value">{c.value}</span>
            <span class="sc-sub">{c.sub}</span>
          </a>
        {/each}
      </div>

      <article class="panel details">
        <header class="card-head">
          <span class="tile"><Icon name="listen" /></span>
          <h2>{t('home.sample_eyebrow')}</h2>
        </header>
        <p class="kicker">{t('home.sample_prompt')}</p>
        <p class="big-id" dir="auto">{sample?.prompt ? promptText(sample.prompt) : t('home.sample_empty')}</p>
        <div class="weave-hero"><Weave seed={sample?.prompt?.code ?? 'nexse'} bars={64} tall /></div>
        <dl class="rows">
          <div><dt><Icon name="layers" size={18} />{t('home.row_type')}</dt><dd>{sample?.prompt ? t(sample.prompt.type === 'read' ? 'home.type_read' : 'home.type_elicit') : '—'}</dd></div>
          <div><dt><Icon name="pin" size={18} />{t('home.row_places')}</dt><dd>{sample?.recordings.length ?? 0}</dd></div>
          <div><dt><Icon name="info" size={18} />{t('home.row_status')}</dt><dd><span class="dot-ok" aria-hidden="true"></span>{t('home.on_map')}</dd></div>
        </dl>
      </article>
    </div>

    <div class="col-mid">
      <div class="pillbar">
        <span class="card-head"><span class="tile"><Icon name="map" /></span><span class="pill-title">{t('home.map_card')}</span></span>
        <a class="btn btn-ghost" href="/map"><Icon name="layers" size={18} />{t('home.open_map')}</a>
      </div>
      <article class="panel map-card">
        <span class="chip-float"><Icon name="shield" size={16} />{t('home.k_chip', { k })}</span>
        <a class="plus" href="/contribute" aria-label={t('home.add_voice')} data-tip={t('home.add_voice')}><Icon name="plus" size={26} /></a>
        <div class="map-wrap"><MiniMap {pins} label={t('home.map_card')} /></div>
        <p class="map-caption">{t('home.title')}</p>
      </article>

      <article class="panel how">
        <header class="card-head">
          <span class="tile"><Icon name="book" /></span>
          <h2>{t('home.how_title')}</h2>
        </header>
        <span class="chip-inline"><Icon name="sparkle" size={16} />{t('home.quick_chip')}</span>
        <ol class="steps">
          {#each steps as n (n)}
            <li>
              <span class="tile sm orange">{n}</span>
              <h3>{t(`home.step${n}_title`)}</h3>
              <p>{t(`home.step${n}_text`)}</p>
            </li>
          {/each}
        </ol>
        <a class="more" href="/how-it-works">{t('home.how_more')} <Icon name="arrow" size={16} /></a>
      </article>
    </div>

    <aside class="col-right panel guide" aria-label={t('home.guide_title')}>
      <header class="guide-head">
        <span class="card-head"><span class="tile"><Icon name="sparkle" /></span><h2>{t('home.guide_title')}</h2></span>
        <a class="tile" href="/faq" aria-label={t('home.faq_more')}><Icon name="arrow" size={18} /></a>
      </header>
      <p class="stamp">{t('home.guide_time')}</p>

      <div class="msg me"><p>{t('faq.account_q')}</p><span class="avatar" aria-hidden="true"><Icon name="user" size={18} /></span></div>
      <div class="msg bot"><span class="orb" aria-hidden="true"></span><div class="bubble">
        <p>{t('faq.account_a')}</p>
        <p class="sub-title"><Icon name="sparkle" size={16} />{t('home.places_title')}</p>
        <div class="place-cards">
          {#each sample?.recordings ?? [] as c (c.id)}
            {@const on = player.current === c.id && player.playing}
            <div class="place-card">
              <div class="pc-top"><span class="strong">{c.place ? placeName({ name: c.place, names: c.place_names }) : placeName({ name: c.province, names: c.province_names })}</span><span class="badge">{t('home.on_map')}</span></div>
              <span class="muted small">{c.place ? placeName({ name: c.province, names: c.province_names }) : t('home.somewhere_in', { province: placeName({ name: c.province, names: c.province_names }) })}</span>
              <div class="pc-wave"><Weave seed={c.id} bars={36} progress={player.current === c.id ? player.progress : 0} /></div>
              <button class="play" aria-pressed={on} onclick={() => toggle(c.id, c.audio)}>
                <Icon name={on ? 'pause' : 'play'} size={16} /><span>{on ? t('map.pause') : t('map.play')}</span>
              </button>
            </div>
          {:else}
            <p class="muted small">{t('home.sample_empty')}</p>
          {/each}
        </div>
      </div></div>

      <div class="msg me"><p>{t('faq.identify_q')}</p><span class="avatar" aria-hidden="true"><Icon name="user" size={18} /></span></div>
      <div class="msg bot"><span class="orb" aria-hidden="true"></span><div class="bubble"><p>{t('faq.identify_a', { k })}</p></div></div>

      <form class="ask" role="search" onsubmit={search}>
        <p class="ask-head"><span><Icon name="sparkle" size={16} />{t('app.name')}</span><a href="/faq">{t('home.faq_more')}</a></p>
        <label class="sr-only" for="ask">{t('home.ask_label')}</label>
        <input id="ask" type="search" placeholder={t('home.ask')} bind:value={ask} lang={i18n.lang} />
        <div class="ask-foot">
          <span class="row">
            <a class="tile sm" href="/contribute" aria-label={t('nav.record')}><Icon name="mic" size={18} /></a>
            <a class="tile sm" href="/listen" aria-label={t('nav.listen')}><Icon name="listen" size={18} /></a>
          </span>
          <button class="tile sm orange send" type="submit" aria-label={t('home.ask_label')}><Icon name="search" size={18} /></button>
        </div>
      </form>
    </aside>
  </div>

  <!-- Why -->
  <section class="panel why">
    <div>
      <p class="eyebrow">{t('home.why_eyebrow')}</p>
      <h2>{t('home.why_title')}</h2>
      <p class="big">{t('home.why_lead')}</p>
      <a class="more" href="/why">{t('home.why_more')} <Icon name="arrow" size={16} /></a>
    </div>
    <div class="why-cols">
      {#each [['1', 'heart'], ['2', 'book'], ['3', 'data']] as [n, icon] (n)}
        <div class="mini-card"><span class="tile"><Icon name={icon} /></span><h3>{t(`home.why${n}_title`)}</h3><p>{t(`home.why${n}_text`)}</p></div>
      {/each}
    </div>
  </section>

  <!-- Promises -->
  <section class="block">
    <div class="block-head">
      <div><p class="eyebrow">{t('home.promise_eyebrow')}</p><h2>{t('home.promise_title')}</h2></div>
      <a class="btn btn-ghost" href="/privacy">{t('home.promise_more')}</a>
    </div>
    <div class="promise-grid">
      {#each promises as [p, icon], i (p)}
        <div class="promise" class:warm={i % 3 === 0}>
          <span class="row-between"><span class="tile"><Icon name={icon} /></span><span class="pn">{String(i + 1).padStart(2, '0')}</span></span>
          <h3>{t(`home.promise_${p}`)}</h3>
          <p>{t(`home.promise_${p}_text`, { k })}</p>
        </div>
      {/each}
    </div>
  </section>

  <!-- Ways to help -->
  <section class="block">
    <div class="block-head"><div><p class="eyebrow">{t('home.help_eyebrow')}</p><h2>{t('home.help_title')}</h2></div></div>
    <div class="ways">
      <article class="way">
        <span class="tile orange"><Icon name="mic" /></span>
        <h3>{t('home.help_record')}</h3><p>{t('home.help_record_text')}</p>
        <span class="badge">{t('home.no_account')}</span>
        <a class="btn btn-primary" href="/contribute">{t('home.cta_record')}</a>
      </article>
      <article class="way">
        <span class="tile dark"><Icon name="listen" /></span>
        <h3>{t('home.help_check')}</h3><p>{t('home.help_check_text')}</p>
        <span class="badge">{t('home.needs_account')}</span>
        <a class="btn" href="/listen">{t('nav.listen')}</a>
      </article>
      <article class="way">
        <span class="tile"><Icon name="code" /></span>
        <h3>{t('home.help_build')}</h3><p>{t('home.help_build_text')}</p>
        <span class="badge">{t('home.no_account')}</span>
        <a class="btn btn-ghost" href={config.value?.repository_url ?? '/about'} rel="noopener">{t('home.help_build_cta')}</a>
      </article>
    </div>
  </section>

  <!-- Community + FAQ -->
  <section class="split">
    <article class="panel">
      <header class="card-head"><span class="tile"><Icon name="users" /></span><h2>{t('home.board_title')}</h2></header>
      {#if board.length}
        <ol class="board flat">
          {#each board as r (r.rank)}
            <li class:top={r.rank <= 3}><span class="rank">{r.rank}</span><span class="name" dir="auto">{r.display_name}</span><span class="count">{r.count}</span></li>
          {/each}
        </ol>
      {:else}
        <p class="muted">{t('home.board_empty')}</p>
      {/if}
      <p class="small muted">{t('home.board_note')}</p>
      <a class="more" href="/community">{t('home.board_more')} <Icon name="arrow" size={16} /></a>
    </article>
    <article class="panel">
      <header class="card-head"><span class="tile"><Icon name="help" /></span><h2>{t('home.faq_title')}</h2></header>
      <div class="faq-list">
        {#each faqs as f (f)}
          <details><summary>{t(`faq.${f}_q`)}</summary><p>{t(`faq.${f}_a`, { k })}</p></details>
        {/each}
      </div>
      <a class="more" href="/faq">{t('home.faq_more')} <Icon name="arrow" size={16} /></a>
    </article>
  </section>

  <!-- Open data -->
  <section class="open">
    <div>
      <p class="eyebrow light">{t('home.data_eyebrow')}</p>
      <h2>{t('home.data_title')}</h2>
      <p>{t('home.data_text', { license: config.value?.dataset_license ?? 'CC BY-SA 4.0' })}</p>
    </div>
    <a class="btn btn-light" href="/data"><Icon name="data" size={18} />{t('home.data_cta')}</a>
  </section>

  <!-- Closing -->
  <section class="closing">
    <h2>{t('home.closing_title')}</h2>
    <p class="lead">{t('home.closing_text')}</p>
    <div class="row center">
      <a class="btn btn-primary" href="/contribute"><Icon name="mic" size={18} />{t('home.cta_record')}</a>
      <a class="btn btn-ghost" href="/map">{t('home.cta_listen')}</a>
    </div>
  </section>
</div>

<style>
  .landing { display: grid; gap: 1.25rem; padding-top: 0.5rem; }
  .panel { background: var(--white); border-radius: var(--radius-lg); box-shadow: var(--shadow); padding: 1.3rem; }
  .row-between { display: flex; justify-content: space-between; align-items: center; }
  .more { display: inline-flex; align-items: center; gap: 0.3rem; font-weight: 600; text-decoration: none; margin-top: 0.8rem; }

  /* heading */
  .head { padding: 0.8rem 0.3rem 0.4rem; }
  .title-line { display: flex; align-items: center; gap: 0.9rem; flex-wrap: wrap; }
  .big-o { font: 700 clamp(2.8rem, 6vw, 4.4rem)/1 var(--sans); letter-spacing: -0.05em; background: var(--orange-grad); -webkit-background-clip: text; background-clip: text; color: transparent; }
  .arrow { width: 72px; height: 2px; background: var(--madder); position: relative; }
  .arrow::after { content: ''; position: absolute; inset-inline-end: -1px; top: -4px; border: 5px solid transparent; border-inline-start: 8px solid var(--madder); }
  :global([dir='rtl']) .arrow::after { border-inline-start-color: transparent; border-inline-end: 8px solid var(--madder); inset-inline-end: auto; inset-inline-start: -1px; }
  h1 { font-size: clamp(1.6rem, 3vw, 2.3rem); margin: 0; }
  .head .lead { margin: 0.9rem 0 0; max-width: 46rem; font-size: 1.08rem; color: var(--ink-2); }
  .cta { margin-top: 1.2rem; }
  .trust { display: flex; align-items: center; gap: 0.4rem; color: var(--muted); font-size: 0.9rem; margin: 0.9rem 0 0; }
  .trust :global(svg) { color: var(--ok); }

  /* bento */
  .bento { display: grid; grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.45fr) minmax(0, 1.05fr); gap: 1.25rem; align-items: start; }
  .col-left, .col-mid { display: grid; gap: 1.25rem; }
  .stats { display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem; }
  .stat-card { background: var(--white); border-radius: 24px; box-shadow: var(--shadow-sm); padding: 1rem; display: flex; flex-direction: column; gap: 0.1rem; text-decoration: none; color: var(--ink); transition: transform 0.15s; }
  .stat-card:hover { transform: translateY(-2px); color: var(--ink); }
  .stat-card.warm { background: var(--peach-grad); }
  .stat-card .tile { box-shadow: none; background: var(--paper); }
  .stat-card.warm .tile { background: var(--white); }
  .stat-card .go { width: 36px; height: 36px; border-radius: 11px; }
  .sc-label { margin-top: 1.1rem; font-weight: 600; font-size: 0.95rem; }
  .sc-value { font: 700 1.6rem/1.2 var(--sans); letter-spacing: -0.03em; }
  .sc-sub { color: var(--muted); font-size: 0.82rem; }

  .details .kicker { color: var(--muted); font-size: 0.85rem; margin: 1.2rem 0 0; }
  .big-id { font: 700 1.5rem/1.2 var(--sans); letter-spacing: -0.02em; margin: 0.2rem 0 0.9rem; overflow-wrap: anywhere; }
  .weave-hero { padding: 0.8rem; background: var(--paper); border-radius: 18px; }
  .rows { margin: 1rem 0 0; display: grid; gap: 0.5rem; }
  .rows div { display: flex; justify-content: space-between; align-items: center; background: var(--soft); border-radius: 14px; padding: 0.7rem 0.9rem; }
  .rows dt { display: flex; align-items: center; gap: 0.5rem; color: var(--muted); }
  .rows dd { margin: 0; font-weight: 600; display: flex; align-items: center; gap: 0.4rem; }
  .dot-ok { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); }

  .pillbar { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
  .pill-title { font-weight: 600; font-size: 1.1rem; }
  .map-card { position: relative; padding: 1rem; overflow: hidden; background: radial-gradient(120% 90% at 70% 20%, var(--white) 0%, var(--soft) 70%); }
  .map-wrap { aspect-ratio: 16 / 10; display: grid; place-items: center; }
  .chip-float { position: absolute; top: 1rem; inset-inline-start: 1rem; z-index: 2; display: inline-flex; align-items: center; gap: 0.4rem; background: var(--white); border-radius: 12px; padding: 0.4rem 0.7rem; box-shadow: var(--shadow-sm); font-size: 0.8rem; font-weight: 600; }
  .plus { position: absolute; top: 1rem; inset-inline-end: 1rem; z-index: 2; width: 54px; height: 54px; border-radius: 16px; background: var(--ink); color: var(--white); display: grid; place-items: center; box-shadow: var(--shadow); }
  .plus:hover { background: var(--madder); color: var(--on-accent); }
  .map-caption { margin: 0.4rem 0.3rem 0; font-weight: 600; color: var(--ink-2); }

  .how { position: relative; }
  .chip-inline { display: inline-flex; align-items: center; gap: 0.4rem; background: var(--paper); border-radius: 12px; padding: 0.35rem 0.7rem; font-size: 0.8rem; font-weight: 600; margin-top: 1rem; }
  .steps { list-style: none; padding: 0; margin: 1rem 0 0; display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.8rem; }
  .steps li { background: var(--soft); border-radius: 18px; padding: 0.9rem; }
  .steps .tile { font-weight: 700; }
  .steps h3 { font-size: 0.98rem; margin: 0.7rem 0 0.3rem; }
  .steps p { margin: 0; color: var(--muted); font-size: 0.85rem; line-height: 1.45; }

  /* guide (chat-like FAQ) */
  .guide { display: flex; flex-direction: column; gap: 0.9rem; position: sticky; top: 90px; }
  .guide-head { display: flex; justify-content: space-between; align-items: center; }
  .guide-head h2 { font-size: 1.15rem; margin: 0; }
  .guide-head .tile { color: var(--ink); }
  .stamp { text-align: center; font-size: 0.75rem; color: var(--muted); margin: 0; display: flex; align-items: center; gap: 0.6rem; }
  .stamp::before, .stamp::after { content: ''; flex: 1; height: 1px; background: var(--line); }
  .msg { display: flex; gap: 0.6rem; align-items: flex-start; }
  .msg p { margin: 0; font-size: 0.9rem; }
  .msg.me { justify-content: flex-end; }
  .msg.me p { background: var(--peach-grad); border-radius: 18px 18px 6px 18px; padding: 0.7rem 0.9rem; max-width: 85%; }
  .avatar { width: 36px; height: 36px; border-radius: 50%; background: var(--ink); color: var(--white); display: grid; place-items: center; flex: none; }
  .orb { width: 36px; height: 36px; border-radius: 50%; flex: none; background: radial-gradient(circle at 30% 30%, #fff 0%, #ffc3a5 30%, #ff5b1f 75%, #c83a0a 100%); box-shadow: 0 4px 12px -4px rgba(255, 91, 31, 0.7); }
  .bubble { background: var(--soft); border-radius: 6px 18px 18px 18px; padding: 0.8rem 0.9rem; min-width: 0; flex: 1; }
  .sub-title { display: flex; align-items: center; gap: 0.4rem; font-weight: 600; margin-top: 0.8rem !important; }
  .place-cards { display: grid; gap: 0.6rem; margin-top: 0.6rem; }
  .place-card { background: var(--white); border-radius: 16px; padding: 0.7rem 0.8rem; display: grid; gap: 0.2rem; box-shadow: var(--shadow-sm); }
  .pc-top { display: flex; justify-content: space-between; align-items: center; gap: 0.4rem; }
  .pc-wave { margin: 0.3rem 0; }
  .play { justify-self: start; min-height: 32px; padding: 0.3rem 0.8rem; font-size: 0.82rem; background: var(--paper); color: var(--ink); box-shadow: none; }
  .play:hover:not(:disabled) { background: var(--peach); color: var(--madder); }
  .play[aria-pressed='true'] { background: var(--orange-grad); color: var(--on-accent); }
  .ask { border-radius: 22px; padding: 0.8rem; background: linear-gradient(var(--white), var(--white)) padding-box, linear-gradient(135deg, #ffb18b, #ff5b1f 50%, #e8d6ff) border-box; border: 2px solid transparent; }
  .ask-head { display: flex; justify-content: space-between; align-items: center; margin: 0 0 0.4rem; font-size: 0.82rem; font-weight: 600; }
  .ask-head span { display: inline-flex; gap: 0.3rem; align-items: center; }
  .ask input { border: 0; background: transparent; padding: 0.3rem 0; box-shadow: none; }
  .ask input:focus { box-shadow: none; }
  .ask-foot { display: flex; justify-content: space-between; align-items: center; margin-top: 0.4rem; }
  .ask .tile:not(.orange) { color: var(--ink); }
  .send { border: 0; padding: 0; min-height: 0; }

  /* lower sections */
  .why { display: grid; grid-template-columns: 1fr 1.6fr; gap: 2rem; padding: 1.8rem; margin-top: 1rem; }
  .why h2 { margin: 0.5rem 0; }
  .big { font-size: 1.15rem; color: var(--ink-2); }
  .why-cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.9rem; }
  .mini-card { background: var(--soft); border-radius: 20px; padding: 1rem; }
  .mini-card .tile { box-shadow: none; }
  .mini-card h3 { font-size: 1rem; margin: 0.8rem 0 0.3rem; }
  .mini-card p { margin: 0; color: var(--muted); font-size: 0.9rem; }

  .block { margin-top: 1.5rem; }
  .block-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
  .block-head h2 { margin: 0.4rem 0 0; }
  .promise-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
  .promise { background: var(--white); border-radius: 24px; padding: 1.2rem; box-shadow: var(--shadow-sm); }
  .promise.warm { background: var(--peach-grad); }
  .promise .tile { box-shadow: none; background: var(--paper); }
  .promise.warm .tile { background: var(--white); }
  .pn { font-weight: 700; color: var(--ochre); }
  .promise h3 { font-size: 1.05rem; margin: 1rem 0 0.3rem; }
  .promise p { margin: 0; color: var(--ink-2); font-size: 0.92rem; }

  .ways { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
  .way { background: var(--white); border-radius: 24px; box-shadow: var(--shadow-sm); padding: 1.3rem; display: flex; flex-direction: column; align-items: flex-start; gap: 0.5rem; }
  .way h3 { margin: 0.6rem 0 0; }
  .way p { color: var(--ink-2); margin: 0; flex: 1; }
  .way .badge { margin-block: 0.4rem; }

  .split { display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; margin-top: 1.5rem; }
  .split .panel { padding: 1.4rem; }
  .board.flat { box-shadow: none; padding: 0; margin: 1rem 0; }
  .faq-list { margin-top: 0.8rem; display: grid; gap: 0.5rem; }
  .faq-list details { background: var(--soft); border-radius: 14px; padding: 0.7rem 0.9rem; }
  .faq-list summary { cursor: pointer; font-weight: 600; }
  .faq-list p { margin: 0.5rem 0 0; color: var(--ink-2); font-size: 0.92rem; }

  .open { margin-top: 1.5rem; background: var(--orange-grad); color: var(--on-accent); border-radius: var(--radius-lg); padding: 2rem; display: flex; gap: 2rem; justify-content: space-between; align-items: center; flex-wrap: wrap; box-shadow: 0 20px 40px -20px rgba(255, 91, 31, 0.7); }
  .open > div { max-width: 42rem; }
  .open h2 { color: var(--on-accent); margin: 0.4rem 0; }
  .open p { margin: 0; opacity: 0.95; }
  .eyebrow.light { color: var(--on-accent); }
  .eyebrow.light::before { background: var(--white); }
  .btn-light { background: #fff; color: #161616; }
  .btn-light:hover { background: #161616; color: #fff; }
  .btn-light:hover { background: var(--white); color: var(--madder); }

  .closing { text-align: center; padding: 3rem 1rem 1rem; }
  .closing h2 { font-size: clamp(1.8rem, 3.5vw, 2.6rem); margin: 0; }
  .closing .lead { margin: 0.6rem auto 1.4rem; }

  @media (max-width: 1280px) {
    .bento { grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr); }
    .col-right { grid-column: 1 / -1; position: static; }
    .place-cards { grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); }
  }
  @media (max-width: 860px) {
    .bento, .why, .split { grid-template-columns: 1fr; }
    .col-mid { order: -1; }
    .steps { grid-template-columns: 1fr 1fr; }
    .why-cols, .promise-grid, .ways { grid-template-columns: 1fr; }
  }
  @media (max-width: 520px) {
    .landing { padding-inline: 0.8rem; }
    .steps { grid-template-columns: 1fr; }
    .arrow { width: 40px; }
  }
</style>
