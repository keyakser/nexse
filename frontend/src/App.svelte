<script lang="ts">
  import { onMount } from 'svelte';
  import { i18n, t, setLang, UI_LANGS, type Lang } from './lib/i18n.svelte';
  import { route, interceptLinks } from './lib/router.svelte';
  import { config } from './lib/config.svelte';
  import { auth, refreshMe } from './lib/auth.svelte';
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
    ['/map', 'nav.map'],
    ['/listen', 'nav.listen'],
    ['/how-it-works', 'nav.how'],
    ['/community', 'nav.community'],
    ['/faq', 'nav.faq'],
  ] as const;

  let shell: HTMLElement;
  let menuOpen = $state(false);
  let online = $state(navigator.onLine);
  onMount(() => {
    interceptLinks(shell);
    void refreshMe();
    const up = () => (online = navigator.onLine);
    addEventListener('online', up);
    addEventListener('offline', up);
    return () => { removeEventListener('online', up); removeEventListener('offline', up); };
  });
  $effect(() => { void route.path; menuOpen = false; });

  const MapView = () => import('./routes/Map.svelte');
  const here = (p: string) => (route.path === p || (p === '/map' && route.path.startsWith('/map')) ? 'page' : undefined);
</script>

<div bind:this={shell} class="shell">
  <a class="skip" href="#main">{t('common.skip_link')}</a>
  <header>
    <div class="bar">
      <a class="brand" href="/" aria-label={t('app.name')}>
        <svg viewBox="0 0 28 28" aria-hidden="true"><g>{#each [6, 14, 22, 10, 18] as h, i (i)}<rect x={2 + i * 5} y={14 - h / 2} width="3" height={h} rx="1.5" fill={['var(--madder)', 'var(--indigo)', 'var(--madder)', 'var(--ochre)', 'var(--indigo)'][i]} />{/each}</g></svg>
        <span>{t('app.name')}</span>
      </a>
      <button class="menu-btn" aria-label={t('nav.menu')} aria-expanded={menuOpen} aria-controls="main-nav" onclick={() => (menuOpen = !menuOpen)}>
        <span aria-hidden="true">{menuOpen ? '✕' : '☰'}</span><span class="menu-label">{t('nav.menu')}</span>
      </button>
      <nav id="main-nav" aria-label="main" class:open={menuOpen}>
        {#each NAV as [href, key] (href)}<a {href} aria-current={here(href)}>{t(key)}</a>{/each}
        <label class="lang-mobile">
          <span>{t('nav.language')}</span>
          <select value={i18n.lang} onchange={(e) => setLang(e.currentTarget.value as Lang)}>
            {#each UI_LANGS as l (l)}<option value={l} lang={l}>{NAMES[l]}</option>{/each}
          </select>
        </label>
      </nav>
      <div class="tools">
        <label class="lang">
          <span class="sr-only">{t('nav.language')}</span>
          <select value={i18n.lang} onchange={(e) => setLang(e.currentTarget.value as Lang)}>
            {#each UI_LANGS as l (l)}<option value={l} lang={l}>{NAMES[l]}</option>{/each}
          </select>
        </label>
        {#if auth.me.authenticated}
          <a class="who" href="/account" aria-label={t('nav.account')} aria-current={here('/account')}><span class="avatar" aria-hidden="true">{auth.me.display_name?.slice(0, 1)}</span><span class="who-name">{auth.me.display_name}</span></a>
        {:else}
          <a class="login" href="/login" aria-current={here('/login')}>{t('nav.login')}</a>
        {/if}
        <a class="btn btn-primary rec" href="/contribute"><span class="rec-dot" aria-hidden="true"></span>{t('nav.record')}</a>
      </div>
    </div>
  </header>

  {#if !online}<p class="notice container" role="status">{t('common.offline')}</p>{/if}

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
    <div class="weave-rule" aria-hidden="true"></div>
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

<style>
  .shell { min-height: 100vh; display: flex; flex-direction: column; }
  header { background: var(--paper); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 20; }
  .bar { max-width: 72rem; margin-inline: auto; padding: 0.55rem 1.25rem; display: flex; align-items: center; gap: 1.5rem; }
  .brand { display: inline-flex; align-items: center; gap: 0.5rem; text-decoration: none; color: var(--ink); font: 600 1.45rem var(--serif); }
  .brand svg { width: 28px; height: 28px; }
  .menu-btn { display: none; background: transparent; color: var(--ink); border: 0; padding: 0.3rem 0.4rem; min-height: 40px; }
  .menu-btn:hover:not(:disabled) { background: var(--paper-2); color: var(--ink); }
  nav[aria-label='main'] { display: flex; gap: 1.3rem; flex-wrap: wrap; flex: 1; }
  nav[aria-label='main'] a { text-decoration: none; color: var(--ink-2); padding-block: 0.4rem; font-weight: 500; border-bottom: 2px solid transparent; }
  nav[aria-label='main'] a:hover { color: var(--ink); border-color: var(--paper-3); }
  nav[aria-label='main'] a[aria-current='page'] { color: var(--ink); border-color: var(--madder); }
  .lang-mobile { display: none; }
  .tools { display: flex; align-items: center; gap: 0.8rem; }
  .lang select { width: auto; min-height: 38px; padding: 0.3rem 0.5rem; border-radius: 999px; background: transparent; font-size: 0.9rem; }
  .login, .who { text-decoration: none; color: var(--ink); font-weight: 600; display: inline-flex; align-items: center; gap: 0.4rem; }
  .avatar { width: 30px; height: 30px; border-radius: 50%; background: var(--indigo); color: var(--white); display: grid; place-items: center; font-weight: 700; text-transform: uppercase; }
  .who-name { max-width: 9rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .rec { min-height: 40px; padding: 0.45rem 1rem; }
  .rec-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--white); box-shadow: 0 0 0 3px rgba(255, 250, 242, 0.35); }
  main { flex: 1; padding-block: 1rem 3rem; }

  footer { background: var(--paper-2); margin-top: auto; }
  .foot { max-width: 72rem; margin-inline: auto; padding: 2.5rem 1.25rem 1rem; display: grid; grid-template-columns: 1.6fr 1fr 1fr 1fr; gap: 2rem; }
  .foot nav { display: flex; flex-direction: column; gap: 0.35rem; }
  .foot nav a { color: var(--ink-2); text-decoration: none; }
  .foot nav a:hover { color: var(--madder); text-decoration: underline; }
  .foot-name { font: 600 1.4rem var(--serif); margin: 0; }
  .foot-h { font-weight: 700; margin: 0 0 0.3rem; font-size: 0.85rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
  .foot-brand p { margin-block: 0.3rem; color: var(--ink-2); }
  .foot-legal { max-width: 72rem; margin: 0 auto; padding: 1rem 1.25rem 2rem; font-size: 0.85rem; color: var(--muted); border-top: 1px solid var(--line); }

  @media (max-width: 1100px) {
    .bar { flex-wrap: wrap; gap: 0.6rem 1rem; }
    .menu-btn { display: inline-flex; }
    nav[aria-label='main'] { order: 3; flex-basis: 100%; flex-direction: column; gap: 0; padding-bottom: 0.5rem; display: none; }
    nav[aria-label='main'].open { display: flex; }
    nav[aria-label='main'] a { padding-block: 0.6rem; border-bottom: 1px solid var(--line); }
    .tools { margin-inline-start: auto; }
    .foot { grid-template-columns: 1fr 1fr; }
    .foot-brand { grid-column: 1 / -1; }
  }
  @media (max-width: 520px) {
    .who-name, .lang { display: none; }
    .menu-label { display: none; }
    .lang-mobile { display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin: 0.6rem 0 0; font-weight: 600; }
    .lang-mobile select { width: auto; }
  }
</style>
