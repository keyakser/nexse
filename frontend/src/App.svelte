<script lang="ts">
  import { onMount } from 'svelte';
  import { i18n, t, setLang, UI_LANGS, type Lang } from './lib/i18n.svelte';
  import { route, interceptLinks, navigate } from './lib/router.svelte';
  import { config } from './lib/config.svelte';
  import { auth, refreshMe } from './lib/auth.svelte';
  import Icon from './components/Icon.svelte';
  import { isDark, toggleTheme } from './lib/theme.svelte';
  import Landing from './routes/Landing.svelte';
  import Contribute from './routes/Contribute.svelte';
  import Withdraw from './routes/Withdraw.svelte';
  import Page from './routes/Page.svelte';
  import HowItWorks from './routes/HowItWorks.svelte';
  import Why from './routes/Why.svelte';
  import Faq from './routes/Faq.svelte';
  import Data from './routes/Data.svelte';
  import Community from './routes/Community.svelte';
  import Auth from './routes/Auth.svelte';
  import Account from './routes/Account.svelte';
  import Listen from './routes/Listen.svelte';

  const NAMES: Record<Lang, string> = {
    kmr: 'Kurmancî', tr: 'Türkçe', en: 'English', ckb: 'سۆرانی', zza: 'Zazakî', ar: 'العربية', fa: 'فارسی',
  };
  const NAV = [
    ['/', 'home', 'nav.home'],
    ['/map', 'map', 'nav.map'],
    ['/listen', 'listen', 'nav.listen'],
    ['/community', 'users', 'nav.community'],
    ['/how-it-works', 'book', 'nav.how'],
    ['/faq', 'help', 'nav.faq'],
    ['/data', 'data', 'nav.data'],
  ] as const;
  const NAV_END = [
    ['/about', 'info', 'nav.about'],
    ['/privacy', 'shield', 'nav.privacy'],
  ] as const;

  let shell: HTMLElement;
  let menuOpen = $state(false);
  let online = $state(navigator.onLine);
  let q = $state('');
  onMount(() => {
    interceptLinks(shell);
    void refreshMe();
    const up = () => (online = navigator.onLine);
    addEventListener('online', up);
    addEventListener('offline', up);
    return () => { removeEventListener('online', up); removeEventListener('offline', up); };
  });
  $effect(() => { void route.path; menuOpen = false; });

  function search(e: SubmitEvent) {
    e.preventDefault();
    const term = q.trim();
    if (!term) return;
    q = '';
    // The map reads ?q= once on load; force a fresh mount when already there.
    if (route.path.startsWith('/map')) location.assign(`/map?q=${encodeURIComponent(term)}`);
    else navigate(`/map?q=${encodeURIComponent(term)}`);
  }

  const MapView = () => import('./routes/Map.svelte');
  const here = (p: string) => (route.path === p || (p === '/map' && route.path.startsWith('/map')) ? 'page' : undefined);
</script>

<div bind:this={shell} class="shell">
  <a class="skip" href="#main">{t('common.skip_link')}</a>
  <header class="top">
    <a class="brand" href="/">
      <span class="logo" aria-hidden="true">
        <svg viewBox="0 0 24 24"><g fill="#fff">{#each [5, 11, 17, 8, 13] as h, i (i)}<rect x={3 + i * 4} y={12 - h / 2} width="2.4" height={h} rx="1.2" />{/each}</g></svg>
      </span>
      <span class="brand-name">{t('app.name')}</span>
    </a>

    <form class="search" role="search" onsubmit={search}>
      <span class="tile sm orange"><Icon name="sparkle" size={18} /></span>
      <label class="sr-only" for="top-search">{t('nav.search')}</label>
      <input id="top-search" type="search" placeholder={t('nav.search')} bind:value={q} lang={i18n.lang} />
      <button class="tile sm" type="submit" aria-label={t('nav.search')}><Icon name="search" size={18} /></button>
    </form>

    <div class="tools">
      <label class="pill lang">
        <Icon name="globe" size={18} />
        <span class="sr-only">{t('nav.language')}</span>
        <select value={i18n.lang} onchange={(e) => setLang(e.currentTarget.value as Lang)}>
          {#each UI_LANGS as l (l)}<option value={l} lang={l}>{NAMES[l]}</option>{/each}
        </select>
      </label>
      <button class="tile theme" type="button" aria-pressed={isDark()} aria-label={isDark() ? t('nav.theme_light') : t('nav.theme_dark')} title={isDark() ? t('nav.theme_light') : t('nav.theme_dark')} onclick={toggleTheme}>
        <Icon name={isDark() ? 'sun' : 'moon'} size={18} />
      </button>
      {#if auth.me.authenticated}
        <a class="who" href="/account" aria-label={t('nav.account')} aria-current={here('/account')}>
          <span class="avatar" aria-hidden="true">{auth.me.display_name?.slice(0, 1)}</span>
          <span class="who-text"><span class="who-name">{auth.me.display_name}</span><span class="who-role">{auth.me.is_reviewer ? t('nav.role_reviewer') : t('nav.role_member')}</span></span>
        </a>
      {:else}
        <a class="who" href="/login" aria-current={here('/login')}>
          <span class="avatar ghost" aria-hidden="true"><Icon name="user" size={18} /></span>
          <span class="who-text"><span class="who-name">{t('nav.login')}</span><span class="who-role">{t('nav.login_sub')}</span></span>
        </a>
      {/if}
      <a class="btn btn-primary rec" href="/contribute"><Icon name="mic" size={18} /><span>{t('nav.record')}</span></a>
      <button class="tile menu-btn" aria-label={t('nav.menu')} aria-expanded={menuOpen} aria-controls="sheet" onclick={() => (menuOpen = !menuOpen)}>
        <Icon name={menuOpen ? 'close' : 'menu'} />
      </button>
    </div>
  </header>

  <div class="body">
    <nav class="rail" aria-label="main">
      <div class="rail-group">
        {#each NAV as [href, icon, key] (href)}
          <a {href} class="rail-item" aria-current={here(href)} aria-label={t(key)} data-tip={t(key)}><Icon name={icon} /></a>
        {/each}
      </div>
      <div class="rail-group">
        {#each NAV_END as [href, icon, key] (href)}
          <a {href} class="rail-item" aria-current={here(href)} aria-label={t(key)} data-tip={t(key)}><Icon name={icon} /></a>
        {/each}
      </div>
    </nav>

    {#if menuOpen}
      <nav id="sheet" class="sheet" aria-label="main">
        {#each [...NAV, ...NAV_END] as [href, icon, key] (href)}
          <a {href} aria-current={here(href)}><span class="tile sm" class:orange={here(href)}><Icon name={icon} size={18} /></span>{t(key)}</a>
        {/each}
        <label class="sheet-lang">
          <span>{t('nav.language')}</span>
          <select value={i18n.lang} onchange={(e) => setLang(e.currentTarget.value as Lang)}>
            {#each UI_LANGS as l (l)}<option value={l} lang={l}>{NAMES[l]}</option>{/each}
          </select>
        </label>
      </nav>
    {/if}

    <div class="content">
      {#if !online}<p class="notice" role="status">{t('common.offline')}</p>{/if}
      <main id="main" class:wide={route.path.startsWith('/map')}>
        {#if route.path === '/'}<Landing />
        {:else if route.path === '/contribute'}<Contribute />
        {:else if route.path === '/withdraw'}<Withdraw />
        {:else if route.path === '/about'}<Page kind="about" />
        {:else if route.path === '/privacy'}<Page kind="privacy" />
        {:else if route.path === '/how-it-works'}<HowItWorks />
        {:else if route.path === '/why'}<Why />
        {:else if route.path === '/faq'}<Faq />
        {:else if route.path === '/data'}<Data />
        {:else if route.path === '/community'}<Community />
        {:else if route.path === '/login'}<Auth mode="login" />
        {:else if route.path === '/signup'}<Auth mode="signup" />
        {:else if route.path === '/account'}<Account />
        {:else if route.path === '/listen'}<Listen />
        {:else if route.path.startsWith('/map')}
          {#await MapView()}
            <p class="container">{t('common.loading')}</p>
          {:then mod}
            <mod.default />
          {:catch}
            <p class="container error">{t('errors.network')}</p>
          {/await}
        {:else}
          <div class="page"><h1 tabindex="-1">{t('errors.not_found')}</h1><a href="/">{t('app.name')}</a></div>
        {/if}
      </main>

      <footer>
        <div class="foot">
          <div class="foot-brand">
            <p class="foot-name">{t('app.name')}</p>
            <p>{t('app.tagline')}</p>
            {#if config.value}
              <p class="small">{config.value.operator_name} · {t('footer.contact', { email: config.value.contact_email })}</p>
            {/if}
          </div>
          <nav aria-label={t('footer.project')}>
            <p class="foot-h">{t('footer.project')}</p>
            <a href="/about">{t('nav.about')}</a><a href="/why">{t('nav.why')}</a><a href="/how-it-works">{t('nav.how')}</a><a href="/faq">{t('nav.faq')}</a>
          </nav>
          <nav aria-label={t('footer.take_part')}>
            <p class="foot-h">{t('footer.take_part')}</p>
            <a href="/contribute">{t('nav.record')}</a><a href="/listen">{t('nav.listen')}</a><a href="/community">{t('nav.community')}</a><a href="/data">{t('nav.data')}</a>
          </nav>
          <nav aria-label={t('footer.your_data')}>
            <p class="foot-h">{t('footer.your_data')}</p>
            <a href="/privacy">{t('nav.privacy')}</a><a href="/withdraw">{t('nav.withdraw')}</a><a href="/faq#community-rules">{t('faq.rules_title')}</a>
            {#if config.value}<a href={config.value.repository_url} rel="noopener">{t('footer.source')}</a>{/if}
          </nav>
        </div>
        {#if config.value}<p class="foot-legal">{t('footer.free', { license: config.value.dataset_license })} {t('footer.no_trackers')}</p>{/if}
      </footer>
    </div>
  </div>
</div>

<style>
  .shell { min-height: 100vh; display: flex; flex-direction: column; }
  .top { position: sticky; top: 0; z-index: 30; background: var(--top-bg); backdrop-filter: blur(12px); display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 1.5rem; padding: 0.9rem 1.5rem; }
  .brand { display: inline-flex; align-items: center; gap: 0.7rem; text-decoration: none; color: var(--ink); }
  .logo { width: 46px; height: 46px; border-radius: 15px; background: var(--orange-grad); display: grid; place-items: center; box-shadow: 0 8px 18px -8px rgba(255, 91, 31, 0.7); }
  .logo svg { width: 26px; height: 26px; }
  .brand-name { font: 700 1.45rem var(--sans); letter-spacing: -0.03em; }

  .search { justify-self: center; width: min(100%, 26rem); display: flex; align-items: center; gap: 0.4rem; background: var(--white); border-radius: 18px; padding: 6px; box-shadow: var(--shadow-sm); }
  .search input { border: 0; background: transparent; min-height: 36px; padding: 0 0.4rem; box-shadow: none; }
  .search input:focus { box-shadow: none; }
  .search button.tile { min-height: 0; padding: 0; box-shadow: none; background: var(--paper); color: var(--ink); }
  .search button.tile:hover { background: var(--paper-2); color: var(--ink); }

  .tools { display: flex; align-items: center; gap: 0.6rem; }
  .pill { display: inline-flex; align-items: center; gap: 0.3rem; background: var(--white); border-radius: 16px; padding: 0 0.3rem 0 0.75rem; box-shadow: var(--shadow-sm); height: 46px; color: var(--ink-2); }
  .pill select { border: 0; background: transparent; min-height: 40px; width: auto; padding: 0 0.4rem; font-weight: 500; box-shadow: none; }
  .who { display: inline-flex; align-items: center; gap: 0.6rem; text-decoration: none; color: var(--ink); padding: 0.2rem 0.4rem; border-radius: 16px; }
  .who:hover { background: var(--white); color: var(--ink); }
  .avatar { width: 42px; height: 42px; border-radius: 50%; background: var(--ink); color: var(--white); display: grid; place-items: center; font-weight: 700; text-transform: uppercase; }
  .avatar.ghost { background: var(--white); color: var(--ink); box-shadow: var(--shadow-sm); }
  .who-text { display: grid; line-height: 1.2; }
  .who-name { font-weight: 600; max-width: 10rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .who-role { font-size: 0.78rem; color: var(--muted); }
  .rec { min-height: 46px; }
  .theme { width: 46px; height: 46px; padding: 0; min-height: 0; border: 0; border-radius: 16px; }
  .theme:hover:not(:disabled) { background: var(--white); color: var(--madder); }
  .menu-btn { display: none; border: 0; padding: 0; min-height: 0; background: var(--white); color: var(--ink); }
  .menu-btn:hover:not(:disabled) { background: var(--white); color: var(--madder); }

  .body { flex: 1; display: grid; grid-template-columns: 88px 1fr; }
  .rail { position: sticky; top: 78px; align-self: start; height: calc(100vh - 78px); display: flex; flex-direction: column; justify-content: space-between; align-items: center; padding: 1.5rem 0 1.5rem; }
  .rail-group { display: flex; flex-direction: column; gap: 0.7rem; }
  .rail-item { width: 52px; height: 52px; border-radius: 17px; background: var(--white); color: var(--ink-2); display: grid; place-items: center; box-shadow: var(--shadow-sm); position: relative; transition: transform 0.12s, color 0.12s; }
  .rail-item:hover { color: var(--madder); transform: translateY(-1px); }
  .rail-item[aria-current='page'] { background: var(--orange-grad); color: var(--on-accent); box-shadow: 0 10px 20px -8px rgba(255, 91, 31, 0.7); }
  .rail-item::after { content: attr(data-tip); position: absolute; inset-inline-start: calc(100% + 10px); top: 50%; transform: translateY(-50%); background: var(--ink); color: var(--white); font-size: 0.8rem; font-weight: 600; padding: 0.3rem 0.6rem; border-radius: 8px; white-space: nowrap; opacity: 0; pointer-events: none; transition: opacity 0.12s; z-index: 5; }
  .rail-item:hover::after, .rail-item:focus-visible::after { opacity: 1; }

  .content { min-width: 0; display: flex; flex-direction: column; }
  main { flex: 1; padding: 0.5rem 1.5rem 3rem 0.5rem; }

  .sheet { position: fixed; z-index: 25; top: 72px; inset-inline: 0.8rem; background: var(--white); border-radius: var(--radius-lg); box-shadow: var(--shadow); padding: 0.8rem; display: grid; gap: 0.2rem; max-height: calc(100vh - 90px); overflow: auto; }
  .sheet a { display: flex; align-items: center; gap: 0.8rem; padding: 0.5rem; border-radius: 14px; text-decoration: none; color: var(--ink); font-weight: 600; }
  .sheet a:hover, .sheet a[aria-current='page'] { background: var(--paper); }
  .sheet .tile { box-shadow: none; background: var(--paper); }
  .sheet .tile.orange { background: var(--orange-grad); }
  .sheet-lang { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.5rem; margin: 0.3rem 0 0; border-top: 1px solid var(--line); padding-top: 0.9rem; }
  .sheet-lang select { width: auto; }

  footer { margin: 0 1.5rem 1.5rem 0.5rem; background: var(--white); border-radius: var(--radius-lg); box-shadow: var(--shadow); }
  .foot { padding: 2rem 2rem 1rem; display: grid; grid-template-columns: 1.6fr 1fr 1fr 1fr; gap: 2rem; }
  .foot nav { display: flex; flex-direction: column; gap: 0.35rem; }
  .foot nav a { color: var(--ink-2); text-decoration: none; }
  .foot nav a:hover { color: var(--madder); }
  .foot-name { font: 700 1.3rem var(--sans); letter-spacing: -0.02em; margin: 0; }
  .foot-h { font-weight: 600; margin: 0 0 0.3rem; font-size: 0.85rem; color: var(--muted); }
  .foot-brand p { margin-block: 0.3rem; color: var(--ink-2); }
  .foot-legal { margin: 0; padding: 1rem 2rem 1.4rem; font-size: 0.85rem; color: var(--muted); border-top: 1px solid var(--line); }

  @media (max-width: 1180px) {
    .who-text { display: none; }
  }
  @media (max-width: 1000px) {
    .top { grid-template-columns: auto 1fr; gap: 0.8rem; padding: 0.7rem 1rem; }
    .search { display: none; }
    .tools { justify-self: end; }
    .lang { display: none; }
    .menu-btn { display: inline-grid; }
    .body { grid-template-columns: 1fr; }
    .rail { display: none; }
    main { padding: 0.5rem 0 3rem; }
    footer { margin: 0 0.8rem 0.8rem; }
    .foot { grid-template-columns: 1fr 1fr; padding: 1.5rem; }
    .foot-brand { grid-column: 1 / -1; }
  }
  @media (max-width: 520px) {
    .rec span { display: none; }
    .rec { padding-inline: 0.9rem; }
    .brand-name { font-size: 1.25rem; }
  }
</style>
