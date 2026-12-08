<script lang="ts">
  import { api, type Unit } from '../lib/api';
  import { i18n, t } from '../lib/i18n.svelte';

  let {
    url,
    label,
    selected = $bindable(null),
  }: { url: string; label: string; selected?: Unit | null } = $props();

  let q = $state('');
  let results = $state<Unit[]>([]);
  let loading = $state(false);
  let failed = $state(false);
  let seq = 0;

  function display(u: Unit): string {
    const own = u.names?.[i18n.lang] || u.names?.kmr;
    const name = u.official_name || u.official_name_latin;
    if (own && own !== name) return `${own} (${name})`;
    const latin = u.official_name_latin && u.official_name_latin !== name ? ` ${u.official_name_latin}` : '';
    const kurdish = u.kurdish_names.map((n) => n.name).filter((n) => n !== name);
    return `${name}${latin}${kurdish.length ? ` (${kurdish.join(' / ')})` : ''}`;
  }

  $effect(() => {
    const query = q;
    const base = url;
    const my = ++seq;
    loading = true;
    const id = setTimeout(async () => {
      try {
        const r = await api<{ results: Unit[] }>(`${base}?q=${encodeURIComponent(query)}`);
        if (my === seq) { results = r.results; failed = false; }
      } catch {
        if (my === seq) failed = true;
      } finally {
        if (my === seq) loading = false;
      }
    }, query ? 200 : 0);
    return () => clearTimeout(id);
  });

  const focus = $derived(results.filter((u) => u.focus));
  const rest = $derived(results.filter((u) => !u.focus));
</script>

{#if selected}
  <p class="row"><strong>{t('place.selected', { name: display(selected) })}</strong>
    <button type="button" class="secondary" onclick={() => (selected = null)}>{t('place.change')}</button></p>
{:else}
  <label for={`search-${label}`}>{label}</label>
  <input id={`search-${label}`} type="search" placeholder={t('place.search')} bind:value={q} autocomplete="off" lang={i18n.lang} />
  {#if failed}<p class="error">{t('errors.network')}</p>{/if}
  <div aria-live="polite" aria-busy={loading}>
    {#if !loading && results.length === 0}<p class="muted">{t('place.no_results')}</p>{/if}
    {#each [[t('place.suggested'), focus], [t('place.all'), rest]] as [heading, list] (heading)}
      {#if (list as Unit[]).length}
        <h3 class="sub">{heading}</h3>
        <ul class="choice-list">
          {#each list as Unit[] as u (u.id)}
            <li><button type="button" onclick={() => (selected = u)}>{display(u)}</button></li>
          {/each}
        </ul>
      {/if}
    {/each}
  </div>
{/if}

<style>
  .sub { font-size: 0.9rem; color: var(--muted); margin-block: 0.8rem 0.3rem; }
  ul { max-block-size: 18rem; overflow-y: auto; }
</style>
