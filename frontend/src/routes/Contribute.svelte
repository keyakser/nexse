<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { api, ApiError, type Consent, type Country, type Prompt, type Session, type Unit, type Variety } from '../lib/api';
  import { config } from '../lib/config.svelte';
  import { i18n, pick, t } from '../lib/i18n.svelte';
  import { enqueue, flush, kv, subscribe } from '../lib/queue';
  import { Recorder, supported, type Take } from '../lib/recorder';
  import PlacePicker from '../components/PlacePicker.svelte';
  import TakeRecorder from '../components/TakeRecorder.svelte';
  import LetterHelper from '../components/LetterHelper.svelte';

  type Step = 'variety' | 'place' | 'profile' | 'consent' | 'spoken' | 'record' | 'free' | 'done';
  const VISIBLE: Step[] = ['variety', 'place', 'profile', 'consent', 'record', 'done'];
  const AGE_BANDS = ['18-29', '30-49', '50-69', '70+'];

  let step = $state<Step>('variety');
  let error = $state('');
  let busy = $state(false);

  // Answers
  let variety = $state<Variety | null>(null);
  let speechLabel = $state('');
  let countries = $state<Country[]>([]);
  let country = $state('TR');
  let province = $state<Unit | null>(null);
  let district = $state<Unit | null>(null);
  let skipDistrict = $state(false);
  let localityNote = $state('');
  let residence = $state('');
  let ageBand = $state('');
  let gender = $state('');
  let pseudonym = $state('');
  let assisted = $state(false);
  let consent = $state<Consent | null>(null);
  let consentMap = $state(false);
  let consentDataset = $state(false);
  let consentTraining = $state(false);
  let email = $state('');

  // Session
  let uploadKey = $state('');
  let token = $state('');
  let session = $state<Session | null>(null);
  let index = $state(0);
  let take = $state<Take | null>(null);
  let altOpen = $state(false);
  let altTake = $state<Take | null>(null);
  let writtenForm = $state('');
  let altForm = $state('');
  let topic = $state('');
  let pending = $state(0);
  let micState = $state<'unknown' | 'ok' | 'denied' | 'unsupported'>('unknown');
  let copied = $state(false);
  let suggestion = $state('');
  let suggestionSent = $state(false);
  let formInput = $state<HTMLInputElement>();
  let altInput = $state<HTMLInputElement>();
  let suggestInput = $state<HTMLTextAreaElement>();

  const recorder = new Recorder();
  const prompt = $derived<Prompt | null>(session?.prompts[index] ?? null);
  const country_ = $derived(countries.find((c) => c.code === country));
  // Lower-case the level terms inside sentences where the language does that.
  const lower = (s: string) => (['tr', 'en'].includes(i18n.lang) ? s.toLocaleLowerCase(i18n.lang) : s);
  const level1 = $derived(pick(country_?.level1_terms, 'Province'));
  const level2 = $derived(pick(country_?.level2_terms, 'District'));
  const script = $derived(variety?.script ?? 'latn');
  const visibleIndex = $derived(Math.max(0, VISIBLE.indexOf(step === 'spoken' ? 'consent' : step === 'free' ? 'record' : step)));

  onMount(() => {
    const unsub = subscribe((n) => (pending = n));
    void (async () => {
      // A withdrawal code that was not yet confirmed as saved is shown again.
      const saved = await kv.get<string>('pendingToken');
      if (saved) { token = saved; step = 'done'; }
      try {
        countries = (await api<{ results: Country[] }>('gazetteer/countries')).results;
      } catch { error = t('errors.network'); }
    })();
    return unsub;
  });
  onDestroy(() => recorder.close());

  function go(s: Step) {
    step = s;
    error = '';
    window.scrollTo(0, 0);
    queueMicrotask(() => document.querySelector<HTMLElement>('main h1')?.focus());
  }

  function explain(e: unknown): string {
    if (e instanceof ApiError) {
      if (e.code === 'network') return t('errors.network');
      if (e.status === 429) return t('errors.rate_limited');
      return `${t('errors.generic')} (${e.message})`;
    }
    return t('errors.generic');
  }

  async function loadConsent() {
    consent = null;
    try { consent = await api<Consent>(`consent?lang=${i18n.lang}`); } catch (e) { error = explain(e); }
  }
  $effect(() => { if (step === 'consent') { void i18n.lang; void loadConsent(); } });

  async function openMic(): Promise<boolean> {
    if (!supported()) { micState = 'unsupported'; return false; }
    try { await recorder.open(); micState = 'ok'; return true; } catch { micState = 'denied'; return false; }
  }

  async function agree() {
    if (!consent || !variety || !province) return;
    busy = true;
    error = '';
    try {
      const r = await api<{ upload_key: string; withdrawal_token: string }>('contributions', {
        body: {
          consent_version: consent.version,
          consent_language: consent.language,
          consent_map: consentMap,
          consent_dataset: consentDataset,
          consent_training: consentTraining,
          variety: variety.code,
          local_speech_label: speechLabel,
          country,
          province: province.id,
          district: skipDistrict ? '' : district?.id ?? '',
          locality_note: localityNote,
          residence_country: residence,
          age_band: ageBand,
          gender,
          pseudonym,
          assisted,
          email,
        },
      });
      uploadKey = r.upload_key;
      token = r.withdrawal_token;
      email = ''; // never kept on the device
      await kv.set('pendingToken', token);
      session = await api<Session>(`prompts/session?variety=${variety.code}`).catch(() => null);
      await openMic();
      go(assisted ? 'spoken' : 'record');
    } catch (e) {
      error = explain(e);
    } finally {
      busy = false;
    }
  }

  async function saveSpoken() {
    if (!take) return;
    await enqueue(uploadKey, take.blob, { kind: 'spoken_consent' });
    take = null;
    go('record');
  }

  async function next(save: boolean) {
    if (save && take && prompt) {
      await enqueue(uploadKey, take.blob, {
        kind: 'prompt', prompt_id: prompt.id, is_local_alternative: false, local_written_form: writtenForm,
      });
      if (altTake) {
        await enqueue(uploadKey, altTake.blob, {
          kind: 'prompt', prompt_id: prompt.id, is_local_alternative: true, local_written_form: altForm,
        });
      }
    }
    take = altTake = null;
    altOpen = false;
    writtenForm = altForm = '';
    if (session && index + 1 < session.prompts.length) index += 1;
    else go('free');
  }

  async function finishFree(save: boolean) {
    if (save && take) await enqueue(uploadKey, take.blob, { kind: 'free_speech', free_speech_topic: topic });
    take = null;
    recorder.close();
    void flush();
    go('done');
  }

  async function copyToken() {
    await navigator.clipboard.writeText(token);
    copied = true;
  }

  async function confirmSaved() {
    await kv.del('pendingToken');
    token = '';
  }

  async function sendSuggestion(e: SubmitEvent) {
    e.preventDefault();
    try {
      await api('suggestions', { uploadKey, body: { text: suggestion } });
      suggestionSent = true;
      suggestion = '';
    } catch (err) { error = explain(err); }
  }
</script>

<section class="container">
  {#if step !== 'done'}
    <p class="muted">{t('common.step', { n: visibleIndex + 1, total: VISIBLE.length })}</p>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}

  {#if step === 'variety'}
    <h1 tabindex="-1">{t('variety.question')}</h1>
    {#if !config.value}<p>{t('common.loading')}</p>
    {:else}
      <ul class="choice-list">
        {#each config.value.varieties as v (v.code)}
          <li>
            <button type="button" aria-pressed={variety?.code === v.code} disabled={!v.active} onclick={() => (variety = v)}>
              <span dir={v.direction}>{v.names.self && !v.names.self.includes('[') ? v.names.self : pick(v.names)}</span>
              <span class="muted">{pick(v.names)}</span>
              {#if !v.active}<span class="badge">{t('variety.inactive')}</span>{/if}
            </button>
          </li>
        {/each}
      </ul>
      {#if !config.value.varieties.some((v) => v.active)}<p class="notice">{t('variety.none')}</p>{/if}
    {/if}
    <label for="speech-label">{t('variety.own_label')}</label>
    <input id="speech-label" type="text" maxlength="200" bind:value={speechLabel} />
    <div class="actions"><span></span>
      <button disabled={!variety} onclick={() => go('place')}>{t('common.continue')}</button></div>

  {:else if step === 'place'}
    <h1 tabindex="-1">{t('place.question', { level1: lower(level1), level2: lower(level2) })}</h1>
    <p class="muted">{t('place.hint')}</p>
    <label for="country">{t('place.country')}</label>
    <select id="country" bind:value={country} onchange={() => { province = null; district = null; }}>
      {#each countries as c (c.code)}<option value={c.code}>{pick(c.names, c.code)}</option>{/each}
    </select>
    <PlacePicker url={`gazetteer/countries/${country}/provinces`} label={level1} bind:selected={province} />
    {#if province}
      {#key province.id}
        {#if !skipDistrict}
          <PlacePicker url={`gazetteer/provinces/${province.id}/districts`} label={level2} bind:selected={district} />
        {/if}
      {/key}
      <label class="check"><input type="checkbox" bind:checked={skipDistrict} />{t('place.district_skip')}</label>
    {/if}
    <label for="locality">{t('place.locality')}</label>
    <input id="locality" type="text" maxlength="200" bind:value={localityNote} />
    <label for="residence">{t('place.residence')}</label>
    <input id="residence" type="text" maxlength="2" pattern="[A-Za-z]{2}" placeholder="DE" bind:value={residence} dir="ltr" class="short" />
    <div class="actions">
      <button class="secondary" onclick={() => go('variety')}>{t('common.back')}</button>
      <button disabled={!province || (!district && !skipDistrict)} onclick={() => go('profile')}>{t('common.continue')}</button>
    </div>

  {:else if step === 'profile'}
    <h1 tabindex="-1">{t('demographics.title')}</h1>
    <p class="muted">{t('demographics.intro')}</p>
    <label for="age">{t('demographics.age')}</label>
    <select id="age" bind:value={ageBand}>
      <option value="">{t('demographics.prefer_not')}</option>
      {#each AGE_BANDS as b (b)}<option value={b}>{b.replace('-', '–')}</option>{/each}
    </select>
    <label for="gender">{t('demographics.gender')}</label>
    <input id="gender" type="text" maxlength="64" bind:value={gender} />
    <label for="pseudonym">{t('demographics.pseudonym')}</label>
    <input id="pseudonym" type="text" maxlength="64" bind:value={pseudonym} />
    <label class="check"><input type="checkbox" bind:checked={assisted} />{t('demographics.assisted')}</label>
    <div class="actions">
      <button class="secondary" onclick={() => go('place')}>{t('common.back')}</button>
      <button onclick={() => go('consent')}>{t('common.continue')}</button>
    </div>

  {:else if step === 'consent'}
    <h1 tabindex="-1">{t('consent.title')}</h1>
    {#if !consent}<p>{t('common.loading')}</p>
    {:else}
      {#if consent.fallback}<p class="notice">{t('common.fallback_notice')}</p>{/if}
      <div class="card consent" lang={consent.language} dir={consent.language === 'en' ? 'ltr' : undefined}>
        {#each consent.text.split(/\n{2,}/) as para, i (i)}<p>{para}</p>{/each}
      </div>
      <p class="muted">{t('consent.version', { version: consent.version })}</p>
      <fieldset>
        <legend class="sr-only">{t('consent.title')}</legend>
        <label class="check"><input type="checkbox" bind:checked={consentMap} required />{t('consent.map')}</label>
        <label class="check"><input type="checkbox" bind:checked={consentDataset} />
          {t('consent.dataset', { license: config.value?.dataset_license ?? '' })}</label>
        <label class="check"><input type="checkbox" bind:checked={consentTraining} />{t('consent.training')}</label>
      </fieldset>
      <p class="notice">{t('consent.recall_notice')}</p>
      <label for="email">{t('consent.email')}</label>
      <input id="email" type="email" autocomplete="email" bind:value={email} dir="ltr" />
      {#if !consentMap}<p class="muted">{t('consent.need_map')}</p>{/if}
      <p class="muted">{t('record.mic_permission')}</p>
    {/if}
    <div class="actions">
      <button class="secondary" onclick={() => go('profile')}>{t('common.back')}</button>
      <button disabled={!consent || !consentMap || busy} onclick={agree}>{t('consent.agree')}</button>
    </div>

  {:else if step === 'spoken'}
    <h1 tabindex="-1">{t('consent.spoken_title')}</h1>
    <p>{t('consent.spoken_hint')}</p>
    {#if micState === 'ok'}<TakeRecorder {recorder} bind:take maxMs={60_000} showTimer />{/if}
    <div class="actions"><span></span><button disabled={!take} onclick={saveSpoken}>{t('common.continue')}</button></div>

  {:else if step === 'record'}
    {#if micState === 'denied'}<h1 tabindex="-1">{t('record.mic_denied')}</h1>
      <button onclick={openMic}>{t('common.retry')}</button>
    {:else if micState === 'unsupported'}<h1 tabindex="-1">{t('record.unsupported')}</h1>
    {:else if !session || !prompt}
      <h1 tabindex="-1">{t('record.no_prompts')}</h1>
      <div class="actions"><span></span><button onclick={() => go('free')}>{t('common.continue')}</button></div>
    {:else}
      <p class="muted">{t('record.progress', { done: index + 1, total: session.prompts.length })}</p>
      <h1 tabindex="-1" class="hint">{prompt.type === 'read' ? t('record.read_hint') : t('record.elicit_hint')}</h1>
      <div class="card prompt">
        {#if prompt.type === 'read'}
          <p class="text" dir="auto">{prompt.text}</p>
          {#if pick(prompt.meaning)}<p class="muted"><strong>{t('record.meaning')}:</strong> {pick(prompt.meaning)}</p>{/if}
        {:else}
          {#if prompt.picture}<img src={prompt.picture} alt={pick(prompt.picture_alt)} />{/if}
          {#if pick(prompt.concept_description) || pick(prompt.meaning)}
            <p class="text">{pick(prompt.concept_description) || pick(prompt.meaning)}</p>{/if}
          {#if pick(prompt.situation)}<p><strong>{t('record.situation')}:</strong> {pick(prompt.situation)}</p>{/if}
          <p class="muted">{t('record.elicit_reminder')}</p>
        {/if}
      </div>
      {#key index}
        <TakeRecorder {recorder} bind:take minMs={prompt.min_duration_ms ?? 600} maxMs={prompt.max_duration_ms ?? 30_000} />
      {/key}
      {#if take}
        <label for="form">{t('record.write_it')}</label>
        <input id="form" type="text" maxlength="2000" dir="auto" bind:this={formInput} bind:value={writtenForm} />
        <LetterHelper target={formInput} bind:value={writtenForm} {script} />
        {#if prompt.type === 'read'}
          <details bind:open={altOpen}>
            <summary>{t('record.say_differently')}</summary>
            {#key index}<TakeRecorder {recorder} bind:take={altTake} />{/key}
            {#if altTake}
              <label for="alt-form">{t('record.write_it')}</label>
              <input id="alt-form" type="text" maxlength="2000" dir="auto" bind:this={altInput} bind:value={altForm} />
              <LetterHelper target={altInput} bind:value={altForm} {script} />
            {/if}
          </details>
        {/if}
      {/if}
      <div class="actions">
        <button class="secondary" onclick={() => next(false)}>{t('record.skip')}</button>
        <button disabled={!take} onclick={() => next(true)}>{t('record.next')}</button>
      </div>
      <button class="secondary finish" onclick={() => go('free')}>{t('record.finish')}</button>
    {/if}

  {:else if step === 'free'}
    <h1 tabindex="-1">{t('freespeech.title')}</h1>
    <p>{t('freespeech.intro')}</p>
    <ul class="choice-list">
      <li><button type="button" aria-pressed={topic === ''} onclick={() => (topic = '')}>{t('freespeech.any_topic')}</button></li>
      {#each session?.topics ?? [] as tp (tp.code)}
        <li><button type="button" aria-pressed={topic === tp.code} onclick={() => (topic = tp.code)}>{pick(tp.texts, tp.code)}</button></li>
      {/each}
    </ul>
    {#if micState === 'ok'}<TakeRecorder {recorder} bind:take minMs={30_000} maxMs={180_000} showTimer />{/if}
    <div class="actions">
      <button class="secondary" onclick={() => finishFree(false)}>{t('freespeech.skip')}</button>
      <button disabled={!take || take.durationMs < 30_000} onclick={() => finishFree(true)}>{t('record.finish')}</button>
    </div>

  {:else if step === 'done'}
    <h1 tabindex="-1">{t('submit.title')}</h1>
    {#if pending > 0}
      <p class="notice" role="status">{t('record.pending', { n: pending })} — {t('submit.keep_open')}</p>
    {:else}
      <p class="success" role="status">{t('record.all_uploaded')}</p>
    {/if}
    <p>{t('submit.review_note')}</p>
    {#if token}
      <div class="card">
        <p><strong>{t('submit.token_intro')}</strong></p>
        <p class="token" dir="ltr"><code>{token}</code></p>
        <p class="row">
          <button class="secondary" onclick={copyToken}>{copied ? t('submit.copied') : t('submit.copy')}</button>
          <a class="button secondary" href={`/withdraw#${encodeURIComponent(token)}`}>{t('withdraw.title')}</a>
          <button onclick={confirmSaved}>{t('submit.saved_confirm')}</button>
        </p>
      </div>
    {/if}
    {#if uploadKey}
      <h2>{t('suggest.title')}</h2>
      {#if suggestionSent}<p class="success">{t('suggest.thanks')}</p>{/if}
      <form onsubmit={sendSuggestion}>
        <label for="suggest">{t('suggest.label')}</label>
        <textarea id="suggest" rows="3" maxlength="2000" dir="auto" bind:this={suggestInput} bind:value={suggestion}></textarea>
        <LetterHelper target={suggestInput} bind:value={suggestion} {script} />
        <div class="actions"><span></span><button type="submit" disabled={!suggestion.trim()}>{t('suggest.send')}</button></div>
      </form>
    {/if}
  {/if}
</section>

<style>
  .hint { font-size: 1.2rem; }
  .prompt .text { font-size: 1.6rem; margin-block: 0.3rem; }
  .prompt img { max-inline-size: 100%; max-block-size: 14rem; border-radius: 8px; }
  .consent { max-block-size: 22rem; overflow-y: auto; white-space: pre-line; }
  .token code { font-size: 0.95rem; word-break: break-all; background: var(--soft); padding: 0.4rem; border-radius: 6px; display: block; }
  .short { max-inline-size: 6rem; }
  fieldset { border: 0; padding: 0; margin: 1rem 0; }
  .finish { margin-top: 1rem; }
  details { margin-top: 1rem; }
  summary { cursor: pointer; color: var(--accent); }
</style>
