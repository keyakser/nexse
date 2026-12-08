<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { api, ApiError, type MapPrompt } from '../lib/api';
  import { auth, refreshMe } from '../lib/auth.svelte';
  import { pick, t } from '../lib/i18n.svelte';

  interface Item {
    id: string; audio: string; kind: string; prompt: MapPrompt | null; topic: string;
    local_alternative: boolean; written_form: string; variety: string;
    place: { province: string; district: string; country: string }; duration_ms: number | null;
  }
  interface Next { remaining: number; recording: Item | null; reasons: Record<string, string>; stats: { reviews_today: number } }

  const GOAL = 10; // a small session goal, like a daily ring
  let data = $state<Next | null>(null);
  let error = $state('');
  let heard = $state(false);
  let playing = $state(false);
  let rejecting = $state(false);
  let reasons = $state<string[]>([]);
  let flag = $state('');
  let session = $state(0);
  let busy = $state(false);
  const audio = new Audio();
  audio.onplay = () => (playing = true);
  audio.onpause = () => (playing = false);
  audio.onended = () => { playing = false; heard = true; };

  async function load() {
    error = '';
    heard = rejecting = false;
    reasons = [];
    flag = '';
    try {
      data = await api<Next>('review/next');
      if (data.recording) audio.src = data.recording.audio;
    } catch (e) {
      error = e instanceof ApiError && e.status === 401 ? 'login' : t('errors.network');
    }
  }

  function toggle() {
    if (audio.paused) void audio.play(); else audio.pause();
  }

  async function vote(decision: 'approve' | 'reject') {
    if (!data?.recording || busy) return;
    if (decision === 'reject' && !reasons.length) { rejecting = true; return; }
    busy = true;
    try {
      await api(`review/${data.recording.id}`, { body: { decision, reasons, flag: flag || undefined } });
      session += 1;
      audio.pause();
      await load();
      void refreshMe();
    } catch (e) {
      error = e instanceof ApiError ? e.message : t('errors.network');
    } finally { busy = false; }
  }

  function onKey(e: KeyboardEvent) {
    if ((e.target as HTMLElement).closest('input, textarea, select')) return;
    if (e.key === ' ' && data?.recording) { e.preventDefault(); toggle(); }
    if (heard && (e.key === 'y' || e.key === 'Y')) void vote('approve');
    if (heard && (e.key === 'n' || e.key === 'N')) rejecting = true;
  }

  onMount(() => { void load(); addEventListener('keydown', onKey); });
  onDestroy(() => { audio.pause(); removeEventListener('keydown', onKey); });

  const rec = $derived(data?.recording ?? null);
  const pct = $derived(Math.min(1, session / GOAL));
  function promptText(p: MapPrompt) {
    return p.type === 'read' ? p.text : pick(p.concept_description) || pick(p.meaning) || p.code;
  }
</script>

<section class="page listen">
  <header class="listen-head">
    <div>
      <p class="eyebrow">{t('listen.eyebrow')}</p>
      <h1 tabindex="-1">{t('listen.title')}</h1>
      <p class="muted">{t('listen.intro')}</p>
    </div>
    <svg class="ring" viewBox="0 0 44 44" role="img" aria-label={t('listen.progress', { n: session, goal: GOAL })}>
      <circle cx="22" cy="22" r="19" class="ring-bg" />
      <circle cx="22" cy="22" r="19" class="ring-fg" stroke-dasharray={`${pct * 119.4} 119.4`} />
      <text x="22" y="26" text-anchor="middle">{session}/{GOAL}</text>
    </svg>
  </header>

  {#if error === 'login' || (auth.ready && !auth.me.authenticated)}
    <div class="panel-card center">
      <h2>{t('listen.need_account')}</h2>
      <p>{t('listen.need_account_text')}</p>
      <p class="row center"><a class="btn btn-primary" href="/signup?next=/listen">{t('auth.signup_title')}</a>
        <a class="btn btn-ghost" href="/login?next=/listen">{t('auth.login_title')}</a></p>
    </div>
  {:else if error}
    <p class="error" role="alert">{error}</p>
  {:else if !data}
    <p>{t('common.loading')}</p>
  {:else if !rec}
    <div class="panel-card center">
      <h2>{t('listen.empty')}</h2>
      <p>{t('listen.empty_text')}</p>
      <p class="row center"><a class="btn btn-primary" href="/contribute">{t('nav.contribute')}</a><a class="btn btn-ghost" href="/map">{t('nav.map')}</a></p>
    </div>
  {:else}
    <div class="clip">
      <p class="clip-label">{rec.prompt?.type === 'elicit' ? t('listen.meaning') : rec.kind === 'free_speech' ? t('map.free_speech') : t('listen.sentence')}</p>
      {#if rec.prompt}<p class="clip-text" dir="auto">{promptText(rec.prompt)}</p>{/if}
      {#if rec.written_form}<p class="muted">{t('map.written')}: <span dir="auto" class="strong">{rec.written_form}</span></p>{/if}
      <p class="clip-meta">{rec.place.district ? `${rec.place.district}, ` : ''}{rec.place.province} · {rec.variety}
        {#if rec.local_alternative}· <span class="badge">{t('map.local_alt')}</span>{/if}</p>

      <button class="play-big" onclick={toggle} aria-pressed={playing}>
        <span aria-hidden="true">{playing ? '❚❚' : '▶'}</span>
        <span class="sr-only">{playing ? t('map.pause') : t('map.play')}</span>
      </button>
      <p class="hint">{heard ? t('listen.question') : t('listen.listen_first')}</p>

      <div class="vote">
        <button class="btn btn-yes" disabled={!heard || busy} onclick={() => vote('approve')}>{t('listen.yes')} <kbd>Y</kbd></button>
        <button class="btn btn-no" disabled={!heard || busy} onclick={() => (rejecting = true)}>{t('listen.no')} <kbd>N</kbd></button>
      </div>

      {#if rejecting}
        <fieldset class="reasons">
          <legend>{t('listen.why_no')}</legend>
          {#each Object.keys(data.reasons) as r (r)}
            <label class="chip"><input type="checkbox" value={r} bind:group={reasons} />{t(`reason.${r}`)}</label>
          {/each}
          <label for="flag">{t('listen.flag')}</label>
          <select id="flag" bind:value={flag}>
            <option value="">—</option>
            <option value="personal_data">{t('flag.personal_data')}</option>
            <option value="abuse">{t('flag.abuse')}</option>
            <option value="wrong_label">{t('flag.wrong_label')}</option>
          </select>
          <button class="btn btn-no" disabled={!reasons.length || busy} onclick={() => vote('reject')}>{t('listen.send_no')}</button>
        </fieldset>
      {/if}
      <p class="row center small"><button class="link" onclick={load}>{t('listen.skip')}</button>
        <span class="muted">{t('listen.remaining', { n: data.remaining })}</span></p>
    </div>
    <details class="guide">
      <summary>{t('listen.guide_title')}</summary>
      <ul><li>{t('listen.guide_1')}</li><li>{t('listen.guide_2')}</li><li>{t('listen.guide_3')}</li><li>{t('listen.guide_4')}</li></ul>
    </details>
  {/if}
</section>
