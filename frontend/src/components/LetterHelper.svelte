<script lang="ts">
  import { t } from '../lib/i18n.svelte';
  import { LETTERS } from '../lib/letters';
  let { target, value = $bindable(''), script = 'latn' }: { target: HTMLInputElement | HTMLTextAreaElement | undefined; value?: string; script?: string } = $props();

  function insert(ch: string) {
    if (!target) { value += ch; return; }
    const s = target.selectionStart ?? value.length;
    const e = target.selectionEnd ?? value.length;
    value = value.slice(0, s) + ch + value.slice(e);
    queueMicrotask(() => { target!.focus(); target!.setSelectionRange(s + ch.length, s + ch.length); });
  }
</script>

<div class="letters" role="group" aria-label={t('keyboard.helper')}>
  {#each [...(LETTERS[script] ?? []), ...(script === 'latn' ? [] : LETTERS.latn)] as ch (ch)}
    <button type="button" class="secondary" onclick={() => insert(ch)}>{ch}</button>
  {/each}
</div>

<style>
  .letters { display: flex; flex-wrap: wrap; gap: 0.3rem; margin-top: 0.4rem; }
  .letters button { min-width: 44px; padding: 0.3rem 0.5rem; }
</style>
