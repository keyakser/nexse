<script lang="ts">
  import { onMount } from 'svelte';
  import { i18n, t, setLang, UI_LANGS, type Lang } from './lib/i18n.svelte';
  import { route, interceptLinks } from './lib/router.svelte';
  import { config } from './lib/config.svelte';
  import Landing from './routes/Landing.svelte';
  import Contribute from './routes/Contribute.svelte';
  import Withdraw from './routes/Withdraw.svelte';
  import Page from './routes/Page.svelte';

  const NAMES: Record<Lang, string> = {
    kmr: 'Kurmancî', tr: 'Türkçe', en: 'English', ckb: 'سۆرانی', zza: 'Zazakî', ar: 'العربية', fa: 'فارسی',
  };

  let shell: HTMLElement;
  let online = $state(navigator.onLine);
  onMount(() => {
    interceptLinks(shell);
    const up = () => (online = navigator.onLine);
    addEventListener('online', up);
    addEventListener('offline', up);
    return () => { removeEventListener('online', up); removeEventListener('offline', up); };
  });

  const MapView = () => import('./routes/Map.svelte');
</script>

<div bind:this={shell}>
  <a class="skip" href="#main">{t('common.skip_link')}</a>
  <header>
    <div class="container wide bar">
      <a class="brand" href="/">{t('app.name')}</a>
      <nav aria-label="main">
        <a href="/map" aria-current={route.path.startsWith('/map') ? 'page' : undefined}>{t('nav.map')}</a>
        <a href="/contribute" aria-current={route.path === '/contribute' ? 'page' : undefined}>{t('nav.contribute')}</a>
        <a href="/about" aria-current={route.path === '/about' ? 'page' : undefined}>{t('nav.about')}</a>
      </nav>
      <label class="lang">
        <span class="sr-only">{t('nav.language')}</span>
        <select value={i18n.lang} onchange={(e) => setLang(e.currentTarget.value as Lang)}>
          {#each UI_LANGS as l (l)}<option value={l} lang={l}>{NAMES[l]}</option>{/each}
        </select>
      </label>
    </div>
  </header>

  {#if !online}<p class="notice container" role="status">{t('common.offline')}</p>{/if}

  <main id="main" class:wide={route.path.startsWith('/map')}>
    {#if route.path === '/'}
      <Landing />
    {:else if route.path === '/contribute'}
      <Contribute />
    {:else if route.path === '/withdraw'}
      <Withdraw />
    {:else if route.path === '/about'}
      <Page kind="about" />
    {:else if route.path === '/privacy'}
      <Page kind="privacy" />
    {:else if route.path.startsWith('/map')}
      {#await MapView()}
        <p class="container">{t('common.loading')}</p>
      {:then mod}
        <mod.default />
      {:catch}
        <p class="container error">{t('errors.network')}</p>
      {/await}
    {:else}
      <div class="container"><h1 tabindex="-1">{t('errors.not_found')}</h1></div>
    {/if}
  </main>

  <footer>
    <div class="container wide">
      <p>
        <a href="/privacy">{t('nav.privacy')}</a> ·
        <a href="/withdraw">{t('nav.withdraw')}</a> ·
        {#if config.value}<a href={config.value.repository_url} rel="noopener">{t('footer.source')}</a>{/if}
      </p>
      {#if config.value}
        <p class="muted">
          {t('footer.free', { license: config.value.dataset_license })}
          {config.value.operator_name} · {t('footer.contact', { email: config.value.contact_email })}
        </p>
      {/if}
    </div>
  </footer>
</div>

<style>
  header { background: var(--card); border-bottom: 1px solid var(--line); }
  .bar { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; padding-block: 0.5rem; }
  .brand { font-weight: 700; font-size: 1.3rem; text-decoration: none; color: var(--accent); }
  nav { display: flex; gap: 1rem; flex: 1; flex-wrap: wrap; }
  nav a { text-decoration: none; padding: 0.4rem 0; }
  nav a[aria-current='page'] { font-weight: 700; border-bottom: 2px solid var(--accent); }
  .lang select { width: auto; min-height: 40px; }
  main { min-height: 60vh; padding-block: 1rem 3rem; }
  footer { border-top: 1px solid var(--line); padding-block: 1rem; font-size: 0.9rem; }
</style>
