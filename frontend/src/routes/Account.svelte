<script lang="ts">
  import { api, ApiError } from '../lib/api';
  import { auth, logout, refreshMe, updateMe } from '../lib/auth.svelte';
  import { t } from '../lib/i18n.svelte';
  import { navigate } from '../lib/router.svelte';

  let displayName = $state(auth.me.display_name ?? '');
  let board = $state(auth.me.show_on_leaderboard ?? false);
  let saved = $state(false);
  let error = $state('');
  let oldPw = $state('');
  let newPw = $state('');
  let pwMsg = $state('');
  let delPw = $state('');
  let delRecordings = $state(false);
  let confirmDelete = $state(false);

  // On a direct page load the session arrives after mount: fill the form once.
  let synced = false;
  $effect(() => {
    if (auth.ready && !auth.me.authenticated) navigate('/login?next=/account', true);
    if (auth.ready && auth.me.authenticated && !synced) {
      synced = true;
      displayName = auth.me.display_name ?? '';
      board = auth.me.show_on_leaderboard ?? false;
    }
  });

  function msg(e: unknown) {
    return e instanceof ApiError ? e.message : t('errors.generic');
  }

  async function save(e: SubmitEvent) {
    e.preventDefault();
    error = '';
    try { await updateMe({ display_name: displayName, show_on_leaderboard: board }); saved = true; }
    catch (err) { error = msg(err); }
  }

  async function changePw(e: SubmitEvent) {
    e.preventDefault();
    try { await api('auth/password', { body: { old: oldPw, new: newPw } }); pwMsg = t('account.pw_changed'); oldPw = newPw = ''; }
    catch (err) { pwMsg = msg(err); }
  }

  async function del(e: SubmitEvent) {
    e.preventDefault();
    try {
      await api('auth/delete', { body: { password: delPw, delete_recordings: delRecordings } });
      await refreshMe();
      navigate('/');
    } catch (err) { error = msg(err); }
  }
</script>

<section class="page narrow">
  {#if auth.me.authenticated}
    <p class="eyebrow">{t('nav.account')}</p>
    <h1 tabindex="-1">{t('account.hello', { name: auth.me.display_name ?? '' })}</h1>

    <div class="stat-row">
      <div class="stat"><span class="num">{auth.me.stats?.approved ?? 0}</span><span>{t('account.approved')}</span></div>
      <div class="stat"><span class="num">{auth.me.stats?.reviews ?? 0}</span><span>{t('account.reviews')}</span></div>
      <div class="stat"><span class="num">{auth.me.stats?.reviews_today ?? 0}<small>/{auth.me.daily_votes}</small></span><span>{t('account.today')}</span></div>
    </div>
    <p class="row"><a class="btn btn-primary" href="/listen">{t('nav.listen')}</a> <a class="btn btn-ghost" href="/contribute">{t('nav.contribute')}</a>
      {#if auth.me.is_reviewer}<a class="btn btn-ghost" href="/validate/">{t('account.reviewer_tools')}</a>{/if}</p>

    <h2>{t('account.profile')}</h2>
    <form class="form-card" onsubmit={save}>
      <label for="dn">{t('auth.display_name')}</label>
      <input id="dn" type="text" maxlength="40" dir="auto" bind:value={displayName} required />
      <label class="check"><input type="checkbox" bind:checked={board} />
        <span>{t('auth.board_optin')}<br /><small class="muted">{t('auth.board_warning')}</small></span></label>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
      {#if saved}<p class="success" role="status">{t('account.saved')}</p>{/if}
      <button class="btn btn-primary" type="submit">{t('account.save')}</button>
    </form>

    <h2>{t('account.password')}</h2>
    <form class="form-card" onsubmit={changePw}>
      <label for="op">{t('account.old_pw')}</label>
      <input id="op" type="password" autocomplete="current-password" bind:value={oldPw} required />
      <label for="np">{t('account.new_pw')}</label>
      <input id="np" type="password" autocomplete="new-password" minlength="12" bind:value={newPw} required />
      {#if pwMsg}<p class="notice" role="status">{pwMsg}</p>{/if}
      <button class="btn btn-ghost" type="submit">{t('account.change_pw')}</button>
    </form>

    <h2>{t('account.leave')}</h2>
    <p class="row"><button class="btn btn-ghost" onclick={async () => { await logout(); navigate('/'); }}>{t('nav.logout')}</button></p>
    <details class="danger-zone">
      <summary>{t('account.delete_title')}</summary>
      <form onsubmit={del}>
        <p>{t('account.delete_text')}</p>
        <label class="check"><input type="checkbox" bind:checked={delRecordings} />{t('account.delete_recordings')}</label>
        <label for="dp">{t('auth.password')}</label>
        <input id="dp" type="password" autocomplete="current-password" bind:value={delPw} required />
        <label class="check"><input type="checkbox" bind:checked={confirmDelete} />{t('account.delete_confirm')}</label>
        <button class="btn btn-danger" type="submit" disabled={!confirmDelete}>{t('account.delete_button')}</button>
      </form>
    </details>
  {/if}
</section>
