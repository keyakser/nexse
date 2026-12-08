<script lang="ts">
  import { api } from '../lib/api';
  import { auth } from '../lib/auth.svelte';
  import { t } from '../lib/i18n.svelte';

  type Row = { rank: number; display_name: string; count: number };
  let metric = $state<'recordings' | 'reviews'>('recordings');
  let period = $state<'week' | 'month' | 'all'>('week');
  let rows = $state<Row[] | null>(null);
  let you = $state<Row | null>(null);
  let totals = $state<Record<string, number | boolean> | null>(null);

  $effect(() => {
    const q = `metric=${metric}&period=${period}`;
    rows = null;
    void api<{ rows: Row[]; you: Row | null }>(`community/leaderboard?${q}`).then((r) => { rows = r.rows; you = r.you; });
  });
  $effect(() => { void api<Record<string, number | boolean>>('community/totals').then((r) => (totals = r)); });
</script>

<section class="page">
  <p class="eyebrow">{t('community.eyebrow')}</p>
  <h1 tabindex="-1">{t('community.title')}</h1>
  <p class="lead-sm">{t('community.intro')}</p>

  {#if totals?.available}
    <div class="stat-row wide">
      {#each ['recordings', 'hours', 'speakers', 'places', 'reviews', 'members'] as k (k)}
        <div class="stat"><span class="num">{totals[k]}</span><span>{t(`totals.${k}`)}</span></div>
      {/each}
    </div>
  {/if}

  <div class="board-controls">
    <div class="seg" role="radiogroup" aria-label={t('community.metric')}>
      <button role="radio" aria-checked={metric === 'recordings'} onclick={() => (metric = 'recordings')}>{t('community.recordings')}</button>
      <button role="radio" aria-checked={metric === 'reviews'} onclick={() => (metric = 'reviews')}>{t('community.reviews')}</button>
    </div>
    <div class="seg" role="radiogroup" aria-label={t('community.period')}>
      {#each ['week', 'month', 'all'] as p (p)}
        <button role="radio" aria-checked={period === p} onclick={() => (period = p as typeof period)}>{t(`community.${p}`)}</button>
      {/each}
    </div>
  </div>

  {#if rows === null}<p>{t('common.loading')}</p>
  {:else if !rows.length}<p class="panel-card">{t('community.empty')}</p>
  {:else}
    <ol class="board">
      {#each rows as r (r.rank)}
        <li class:me={you?.rank === r.rank} class:top={r.rank <= 3}>
          <span class="rank">{r.rank}</span>
          <span class="name" dir="auto">{r.display_name}</span>
          <span class="bar" style:inline-size={`${Math.max(4, (r.count / rows[0].count) * 100)}%`} aria-hidden="true"></span>
          <span class="count">{r.count}</span>
        </li>
      {/each}
    </ol>
  {/if}

  <aside class="note">
    <h2>{t('community.privacy_title')}</h2>
    <p>{t('community.privacy_text')}</p>
    {#if auth.me.authenticated}
      <a href="/account">{auth.me.show_on_leaderboard ? t('community.manage') : t('community.join_board')}</a>
    {:else}
      <a class="btn btn-primary" href="/signup">{t('auth.signup_title')}</a>
    {/if}
  </aside>
</section>
