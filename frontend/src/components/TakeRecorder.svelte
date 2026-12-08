<script lang="ts">
  import { onDestroy } from 'svelte';
  import { t } from '../lib/i18n.svelte';
  import { check, type Recorder, type Take, type Warning } from '../lib/recorder';

  let {
    recorder,
    take = $bindable(null),
    minMs = 600,
    maxMs = 30_000,
    showTimer = false,
  }: { recorder: Recorder; take?: Take | null; minMs?: number; maxMs?: number; showTimer?: boolean } = $props();

  let level = $state(0);
  let recording = $state(false);
  let elapsed = $state(0);
  let warning = $state<Warning>(null);
  let url = $state('');
  let timer = 0;

  function fmt(ms: number) {
    const s = Math.floor(ms / 1000);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }

  async function start() {
    take = null;
    warning = null;
    recorder.onLevel = (l) => (level = l);
    recorder.start();
    recording = true;
    timer = window.setInterval(() => {
      elapsed = recorder.elapsedMs();
      if (elapsed >= maxMs) void stop();
    }, 200);
  }

  async function stop() {
    clearInterval(timer);
    if (!recording) return;
    recording = false;
    const result = await recorder.stop();
    warning = check(result, minMs);
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(result.blob);
    take = result;
  }

  onDestroy(() => {
    clearInterval(timer);
    if (url) URL.revokeObjectURL(url);
  });
</script>

<div class="rec">
  <div class="row">
    {#if recording}
      <button class="stop" onclick={stop}>■ {t('record.stop')}</button>
      <span role="status">{t('record.recording')}</span>
    {:else}
      <button onclick={start}>● {take ? t('record.again') : t('record.start')}</button>
    {/if}
    {#if showTimer}<span class="timer" aria-live="off">{fmt(elapsed)} / {fmt(maxMs)}</span>{/if}
  </div>
  <div class="meter" role="meter" aria-label={t('record.level')} aria-valuemin="0" aria-valuemax="100"
    aria-valuenow={Math.round(level * 100)}>
    <div class="fill" style:inline-size={`${Math.round(level * 100)}%`}></div>
  </div>
  {#if take && url}
    <audio controls src={url}></audio>
    {#if warning === 'too_quiet'}<p class="notice">{t('record.too_quiet')}</p>{/if}
    {#if warning === 'clipping'}<p class="notice">{t('record.clipping')}</p>{/if}
    {#if warning === 'too_short'}<p class="notice">{showTimer ? t('freespeech.too_short') : t('record.too_short')}</p>{/if}
  {/if}
</div>

<style>
  .rec { display: grid; gap: 0.6rem; margin-block: 1rem; }
  .stop { background: var(--danger); border-color: var(--danger); }
  .meter { block-size: 10px; background: var(--line); border-radius: 5px; overflow: hidden; }
  .fill { block-size: 100%; background: var(--accent); }
  .timer { font-variant-numeric: tabular-nums; }
  audio { inline-size: 100%; }
</style>
