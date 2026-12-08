<script lang="ts">
  import { ApiError } from '../lib/api';
  import { auth, login, signup } from '../lib/auth.svelte';
  import { i18n, t } from '../lib/i18n.svelte';
  import { navigate } from '../lib/router.svelte';

  let { mode }: { mode: 'login' | 'signup' } = $props();

  let username = $state('');
  let password = $state('');
  let displayName = $state('');
  let board = $state(false);
  let rules = $state(false);
  let error = $state('');
  let busy = $state(false);

  const next = new URLSearchParams(location.search).get('next') || '/listen';

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = '';
    try {
      if (mode === 'login') await login(username, password);
      else
        await signup({
          username, password, display_name: displayName || username,
          show_on_leaderboard: board, accept_rules: rules, ui_language: i18n.lang,
        });
      navigate(next.startsWith('/') ? next : '/listen');
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) error = t('errors.rate_limited');
      else if (err instanceof ApiError && err.code !== 'network') error = t(`auth.err.${err.code}`) === `auth.err.${err.code}` ? err.message : t(`auth.err.${err.code}`);
      else error = t('errors.network');
    } finally {
      busy = false;
    }
  }
</script>

<section class="page narrow">
  <p class="eyebrow">{t('auth.eyebrow')}</p>
  <h1 tabindex="-1">{mode === 'login' ? t('auth.login_title') : t('auth.signup_title')}</h1>
  {#if auth.me.authenticated}
    <p class="success">{t('auth.already', { name: auth.me.display_name ?? '' })} <a href="/account">{t('nav.account')}</a></p>
  {:else}
    {#if mode === 'signup'}
      <p class="lead-sm">{t('auth.signup_intro')}</p>
      <ul class="ticks">
        <li>{t('auth.no_email')}</li>
        <li>{t('auth.record_without')}</li>
      </ul>
    {/if}
    <form class="form-card" onsubmit={submit}>
      <label for="username">{t('auth.username')}</label>
      <input id="username" type="text" autocomplete="username" autocapitalize="none" spellcheck="false"
        dir="ltr" minlength="3" maxlength="30" required bind:value={username} />
      {#if mode === 'signup'}<p class="hint">{t('auth.username_hint')}</p>{/if}

      <label for="password">{t('auth.password')}</label>
      <input id="password" type="password" autocomplete={mode === 'login' ? 'current-password' : 'new-password'}
        minlength={mode === 'signup' ? 12 : 1} required bind:value={password} />
      {#if mode === 'signup'}<p class="hint">{t('auth.password_hint')}</p>{/if}

      {#if mode === 'signup'}
        <label for="display">{t('auth.display_name')}</label>
        <input id="display" type="text" maxlength="40" dir="auto" bind:value={displayName} placeholder={username} />
        <p class="hint">{t('auth.display_hint')}</p>
        <label class="check"><input type="checkbox" bind:checked={board} />
          <span>{t('auth.board_optin')}<br /><small class="muted">{t('auth.board_warning')}</small></span></label>
        <label class="check"><input type="checkbox" bind:checked={rules} required />
          <span>{t('auth.rules')} <a href="/faq#community-rules">{t('auth.rules_link')}</a></span></label>
      {/if}

      {#if error}<p class="error" role="alert">{error}</p>{/if}
      <button class="btn btn-primary block" type="submit" disabled={busy}>
        {mode === 'login' ? t('auth.login_button') : t('auth.signup_button')}
      </button>
    </form>
    <p class="switch">
      {#if mode === 'login'}{t('auth.no_account')} <a href="/signup">{t('auth.signup_title')}</a>
      {:else}{t('auth.have_account')} <a href="/login">{t('auth.login_title')}</a>{/if}
    </p>
    {#if mode === 'login'}<p class="hint">{t('auth.forgot')}</p>{/if}
  {/if}
</section>
