<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { api, ApiError } from '../lib/api';
  import { route } from '../lib/router.svelte';

  // The code may arrive in the URL fragment (never sent to the server).
  let code = $state(route.hash.startsWith('#') ? decodeURIComponent(route.hash.slice(1)) : '');
  let phase = $state<'idle' | 'busy' | 'done' | 'invalid' | 'error'>('idle');
  let confirmed = $state(false);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    phase = 'busy';
    try {
      await api('withdraw', { body: { token: code.trim() } });
      phase = 'done';
      history.replaceState({}, '', '/withdraw');
    } catch (err) {
      phase = err instanceof ApiError && err.status === 404 ? 'invalid' : 'error';
    }
  }
</script>

<section class="container">
  <h1 tabindex="-1">{t('withdraw.title')}</h1>
  {#if phase === 'done'}
    <p class="success" role="status">{t('withdraw.done')}</p>
  {:else}
    <form onsubmit={submit}>
      <label for="code">{t('withdraw.code')}</label>
      <input id="code" type="text" autocomplete="off" spellcheck="false" dir="ltr" bind:value={code} required />
      <p>{t('withdraw.confirm')}</p>
      <label class="check"><input type="checkbox" bind:checked={confirmed} />{t('withdraw.button')}</label>
      {#if phase === 'invalid'}<p class="error" role="alert">{t('withdraw.invalid')}</p>{/if}
      {#if phase === 'error'}<p class="error" role="alert">{t('errors.generic')}</p>{/if}
      <div class="actions">
        <button class="danger" type="submit" disabled={!confirmed || !code.trim() || phase === 'busy'}>
          {t('withdraw.button')}
        </button>
      </div>
    </form>
  {/if}
</section>
