<script lang="ts">
  import { onDestroy, onMount, untrack } from 'svelte';
  import maplibregl, { type GeoJSONSource, type Map as MLMap, type StyleSpecification } from 'maplibre-gl';
  import 'maplibre-gl/dist/maplibre-gl.css';
  import {
    api, ApiError, type FC, type KurdishName, type MapPrompt, type MapStats, type SearchResult,
    type Spellings, type UnitDetail, type WordMap,
  } from '../lib/api';
  import { i18n, pick, placeName, t } from '../lib/i18n.svelte';
  import { cssVar, isDark } from '../lib/theme.svelte';
  import UnitPanel from '../components/UnitPanel.svelte';

  // Okabe–Ito: distinguishable with common colour-vision deficiencies.
  const PALETTE = ['#0072B2', '#E69F00', '#009E73', '#CC79A7', '#56B4E9', '#D55E00', '#F0E442', '#000000'];
  // Theme-dependent map colours come from CSS tokens (MapLibre can't read CSS).
  const hiddenFill = () => cssVar('--map-hidden') || '#e3e3e3';
  const TAGS = ['phonological', 'lexical', 'morphological', 'syntactic', 'orthographic'];

  let container: HTMLDivElement;
  let map: MLMap | null = null;
  let markers: maplibregl.Marker[] = [];
  let stats = $state<MapStats | null>(null);
  let provinces = $state<FC | null>(null);
  let districtCache = new Map<string, FC>();
  let loadError = $state('');

  // URL state is read once, before any effect rewrites the address bar.
  const initial = new URLSearchParams(location.search);
  let mode = $state<'place' | 'word'>(initial.get('prompt') ? 'word' : 'place');
  let selected = $state<UnitDetail | null>(null);
  let compareA = $state<UnitDetail | null>(null);
  let comparing = $state(false);
  let unitError = $state('');
  let tag = $state(initial.get('tag') ?? '');
  let kriOn = $state(false);

  let prompts = $state<MapPrompt[]>([]);
  let wordPrompt = $state<number | null>(initial.get('prompt') ? Number(initial.get('prompt')) : null);
  let wordmap = $state<WordMap | null>(null);
  let spellings = $state<Spellings | null>(null);

  let query = $state(initial.get('q') ?? '');
  let results = $state<SearchResult | null>(null);

  const publicProvinces = $derived(
    (provinces?.features ?? []).filter((f) => f.properties.public).map((f) => f.properties)
      .sort((a, b) => a.name_latin.localeCompare(b.name_latin)),
  );

  function kurdish(names: KurdishName[], official: string): string {
    const k = names.map((n) => n.name).filter((n) => n !== official);
    return k.join(' / ');
  }

  function setUrl() {
    if (!map) return; // keep the initial URL until the map has restored it
    const q = new URLSearchParams();
    if (selected) q.set('unit', selected.unit.id);
    if (compareA && comparing) q.set('compare', compareA.unit.id);
    if (mode === 'word' && wordPrompt) q.set('prompt', String(wordPrompt));
    if (tag) q.set('tag', tag);
    history.replaceState({}, '', `/map${q.size ? '?' + q : ''}`);
  }

  async function loadDistricts(provinceId: string): Promise<FC> {
    let fc = districtCache.get(provinceId);
    if (!fc) {
      fc = await api<FC>(`map/provinces/${provinceId}/districts`);
      districtCache.set(provinceId, fc);
    }
    return fc;
  }

  function provinceOf(unitId: string): string {
    return unitId.split('.').slice(0, 2).join('.');
  }

  async function showDistrictsFor(provinceIds: string[]) {
    const all = await Promise.all([...new Set(provinceIds)].map(loadDistricts));
    const merged: FC = { type: 'FeatureCollection', features: all.flatMap((f) => f.features) };
    (map?.getSource('districts') as GeoJSONSource | undefined)?.setData(merged as never);
    return merged;
  }

  async function selectUnit(id: string, fly = true) {
    unitError = '';
    try {
      const d = await api<UnitDetail>(`map/units/${encodeURIComponent(id)}${tag ? `?tag=${tag}` : ''}`);
      if (comparing && compareA && compareA.unit.id !== d.unit.id) {
        selected = d;
      } else {
        selected = d;
        if (!comparing) compareA = null;
      }
      const prov = d.unit.level === 'district' ? d.unit.province!.id : d.unit.id;
      if (mode === 'place') await showDistrictsFor([prov]);
      highlight();
      if (fly) {
        const f = provinces?.features.find((x) => x.id === prov);
        if (f && map) map.flyTo({ center: f.properties.centroid, zoom: Math.max(map.getZoom(), 6.5) });
      }
      setUrl();
      queueMicrotask(() => document.getElementById('panel-heading')?.focus());
    } catch (e) {
      unitError = e instanceof ApiError && e.code === 'not_public' ? t('map.not_public') : t('errors.network');
    }
  }

  function highlight() {
    if (!map) return;
    const ids = [selected?.unit.id, comparing ? compareA?.unit.id : undefined].filter(Boolean) as string[];
    const filter = ['in', ['get', 'id'], ['literal', ids]] as never;
    map.setFilter('province-selected', filter);
    map.setFilter('district-selected', filter);
  }

  function startCompare() {
    compareA = selected;
    comparing = true;
    selected = null;
    setUrl();
  }

  function endCompare() {
    comparing = false;
    selected = compareA;
    compareA = null;
    highlight();
    setUrl();
  }

  async function random() {
    try {
      const r = await api<{ unit: string }>('map/random');
      await selectUnit(r.unit);
    } catch { unitError = t('map.no_places'); }
  }

  // --- word map --------------------------------------------------------------
  async function loadWordmap() {
    if (!wordPrompt) return;
    const q = `prompt=${wordPrompt}${tag ? `&tag=${tag}` : ''}`;
    [wordmap, spellings] = await Promise.all([
      api<WordMap>(`map/wordmap?${q}`),
      api<Spellings>(`map/spellings?${q}`),
    ]);
    paintWordmap();
    setUrl();
  }

  function groupColor(id: number | null): string {
    if (id === null || !wordmap) return '#8a8f8c';
    const i = wordmap.groups.findIndex((g) => g.id === id);
    const c = PALETTE[i % PALETTE.length];
    return c === '#000000' && isDark() ? '#f2f2f2' : c;
  }

  async function paintWordmap() {
    if (!map || !wordmap) return;
    const colors = new Map(wordmap.units.map((u) => [u.unit, groupColor(u.dominant)]));
    const districtUnits = wordmap.units.map((u) => u.unit).filter((u) => u.split('.').length > 2);
    await showDistrictsFor(districtUnits.map(provinceOf));
    const expr = ['match', ['get', 'id'], ...[...colors].flat(), 'rgba(0,0,0,0)'] as never;
    const has = colors.size > 0;
    map.setPaintProperty('district-fill', 'fill-color', has ? expr : 'rgba(0,0,0,0)');
    map.setPaintProperty('province-fill', 'fill-color', has ? (['match', ['get', 'id'], ...[...colors].flat(), hiddenFill()] as never) : hiddenFill());
    map.setFilter('district-fill', ['in', ['get', 'id'], ['literal', districtUnits]] as never);
  }

  function resetPaint() {
    if (!map) return;
    map.setPaintProperty('province-fill', 'fill-color', choropleth());
    map.setPaintProperty('district-fill', 'fill-color', districtChoropleth());
    map.setFilter('district-fill', null);
  }

  // Repaint when the theme changes.
  $effect(() => {
    void isDark();
    untrack(() => {
      if (!map?.getLayer('province-fill')) return;
      if (map.getLayer('bg')) map.setPaintProperty('bg', 'background-color', cssVar('--map-bg'));
      for (const id of ['province-line', 'district-line']) map.setPaintProperty(id, 'line-color', cssVar('--map-line'));
      for (const id of ['province-selected', 'district-selected', 'kri-line']) map.setPaintProperty(id, 'line-color', cssVar('--ink'));
      if (mode === 'word' && wordmap) void paintWordmap();
      else resetPaint();
    });
  });

  function choropleth() {
    return ['case', ['get', 'public'],
      ['interpolate', ['linear'], ['get', 'contributors'], 3, '#ffc9ae', 30, '#e2470f'], hiddenFill()] as never;
  }
  function districtChoropleth() {
    return ['case', ['get', 'public'],
      ['interpolate', ['linear'], ['get', 'contributors'], 3, '#ffa47a', 20, '#c63c0b'], 'rgba(0,0,0,0)'] as never;
  }

  $effect(() => {
    const m = mode;
    untrack(() => {
      if (m === 'word') void loadWordmap();
      else { wordmap = spellings = null; resetPaint(); setUrl(); }
    });
  });

  // --- search ----------------------------------------------------------------
  let searchTimer = 0;
  $effect(() => {
    const q = query.trim();
    clearTimeout(searchTimer);
    if (q.length < 2) { results = null; return; }
    searchTimer = window.setTimeout(async () => {
      try { results = await api<SearchResult>(`map/search?q=${encodeURIComponent(q)}`); } catch { results = null; }
    }, 250);
  });

  function openPrompt(id: number) {
    wordPrompt = id;
    mode = 'word';
    query = '';
    void loadWordmap();
  }

  // --- labels ----------------------------------------------------------------
  function renderLabels() {
    markers.forEach((m) => m.remove());
    markers = [];
    if (!map || !provinces) return;
    for (const f of provinces.features) {
      const p = f.properties;
      if (!p.public && !p.focus) continue;
      const el = document.createElement('button');
      el.className = 'map-label' + (p.public ? ' public' : '');
      el.type = 'button';
      el.tabIndex = -1; // the list below is the keyboard route
      const own = placeName(p);
      const k = own === p.name ? kurdish(p.kurdish_names, p.name) : '';
      el.textContent = k ? `${own} · ${k}` : own;
      if (p.public) el.addEventListener('click', () => void selectUnit(p.id));
      markers.push(new maplibregl.Marker({ element: el }).setLngLat(p.centroid).addTo(map));
    }
  }

  onMount(() => {
    void (async () => {
      try {
        stats = await api<MapStats>('map/stats');
        provinces = await api<FC>('map/provinces');
        prompts = (await api<{ prompts: MapPrompt[] }>('map/prompts')).prompts;
      } catch {
        loadError = t('errors.network');
        return;
      }
      const style: StyleSpecification | string = stats.basemap_style_url || {
        version: 8,
        sources: {},
        layers: [{ id: 'bg', type: 'background', paint: { 'background-color': cssVar('--map-bg') || '#f2f2f2' } }],
      };
      map = new maplibregl.Map({
        container,
        style,
        center: [42.5, 37.5],
        zoom: 4.6,
        minZoom: 3,
        maxZoom: 11,
        attributionControl: { compact: true, customAttribution: 'Boundaries: geoBoundaries (CC BY 4.0)' },
        dragRotate: false,
        pitchWithRotate: false,
      });
      map.touchZoomRotate.disableRotation();
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');
      map.on('load', () => {
        if (!map || !provinces) return;
        map.addSource('provinces', { type: 'geojson', data: provinces as never, promoteId: 'id' });
        map.addSource('districts', { type: 'geojson', data: { type: 'FeatureCollection', features: [] }, promoteId: 'id' });
        map.addSource('kri', { type: 'geojson', data: new URL('/api/v1/map/kri', location.origin).href });
        map.addLayer({ id: 'province-fill', type: 'fill', source: 'provinces', paint: { 'fill-color': choropleth(), 'fill-opacity': 0.85 } });
        map.addLayer({ id: 'province-line', type: 'line', source: 'provinces', paint: { 'line-color': cssVar('--map-line'), 'line-width': 1 } });
        map.addLayer({ id: 'district-fill', type: 'fill', source: 'districts', paint: { 'fill-color': districtChoropleth(), 'fill-opacity': 0.9 } });
        map.addLayer({ id: 'district-line', type: 'line', source: 'districts', paint: { 'line-color': cssVar('--map-line'), 'line-width': 0.6 } });
        map.addLayer({ id: 'province-selected', type: 'line', source: 'provinces', filter: ['in', ['get', 'id'], ['literal', []]], paint: { 'line-color': cssVar('--ink'), 'line-width': 3 } });
        map.addLayer({ id: 'district-selected', type: 'line', source: 'districts', filter: ['in', ['get', 'id'], ['literal', []]], paint: { 'line-color': cssVar('--ink'), 'line-width': 3 } });
        map.addLayer({ id: 'kri-line', type: 'line', source: 'kri', layout: { visibility: 'none' }, paint: { 'line-color': cssVar('--ink'), 'line-width': 2, 'line-dasharray': [2, 2] } });
        map.on('click', (e) => {
          const hits = map!.queryRenderedFeatures(e.point, { layers: ['district-fill', 'province-fill'] });
          const d = hits.find((h) => h.layer.id === 'district-fill' && h.properties.public);
          const p = hits.find((h) => h.layer.id === 'province-fill');
          if (d) void selectUnit(String(d.id), false);
          else if (p?.properties.public) void selectUnit(String(p.id));
          else if (p) unitError = t('map.not_public');
        });
        for (const layer of ['province-fill', 'district-fill']) {
          map.on('mouseenter', layer, () => (map!.getCanvas().style.cursor = 'pointer'));
          map.on('mouseleave', layer, () => (map!.getCanvas().style.cursor = ''));
        }
        renderLabels();
        // Restore state from the URL.
        if (mode === 'word') void loadWordmap();
        const compare = initial.get('compare');
        const unit = initial.get('unit');
        void (async () => {
          if (compare) { await selectUnit(compare); startCompare(); }
          if (unit) await selectUnit(unit);
        })();
      });
    })();
  });

  onDestroy(() => { markers.forEach((m) => m.remove()); map?.remove(); });

  function applyKri() {
    if (map?.getLayer('kri-line')) map.setLayoutProperty('kri-line', 'visibility', kriOn ? 'visible' : 'none');
  }

  // Re-fetch with the variation filter.
  let lastTag = initial.get('tag') ?? '';
  $effect(() => {
    const current = tag;
    untrack(() => {
      if (current === lastTag) return;
      lastTag = current;
      if (selected) void selectUnit(selected.unit.id, false);
      if (mode === 'word') void loadWordmap();
    });
  });

  function promptLabel(p: MapPrompt) {
    return p.type === 'read' ? p.text : pick(p.concept_description) || pick(p.meaning) || p.code;
  }
</script>

<div class="layout">
  <div class="map" bind:this={container} role="region" aria-label={t('map.title')}>
    {#if loadError}<p class="error overlay">{loadError}</p>{/if}
  </div>

  <aside class="panel" aria-labelledby="panel-heading">
    <div class="tabs" role="tablist">
      <button role="tab" aria-selected={mode === 'place'} class:secondary={mode !== 'place'} onclick={() => (mode = 'place')}>{t('map.title')}</button>
      <button role="tab" aria-selected={mode === 'word'} class:secondary={mode !== 'word'} onclick={() => (mode = 'word')}>{t('map.wordmap')}</button>
    </div>

    <label class="search"><span class="sr-only">{t('map.search')}</span>
      <input type="search" placeholder={t('map.search')} bind:value={query} lang={i18n.lang} /></label>
    {#if results}
      <div class="card results">
        {#if results.places.length}<h3>{t('map.search_places')}</h3>
          <ul>{#each results.places as p (p.id)}<li>
            {#if p.public}<button class="link" onclick={() => { query = ''; mode = 'place'; void selectUnit(p.id); }}>{placeName(p)}</button>
            {:else}<span class="muted">{placeName(p)}</span>{/if}</li>{/each}</ul>{/if}
        {#if results.forms.length}<h3>{t('map.search_forms')}</h3>
          <ul>{#each results.forms as f, i (i)}<li><button class="link" dir="auto" onclick={() => openPrompt(f.prompt)}>{f.form}</button> ({f.recordings})</li>{/each}</ul>{/if}
        {#if results.prompts.length}<h3>{t('map.search_prompts')}</h3>
          <ul>{#each results.prompts as p (p.id)}<li><button class="link" dir="auto" onclick={() => openPrompt(p.id)}>{p.text || p.code}</button></li>{/each}</ul>{/if}
      </div>
    {/if}

    <div class="row filters">
      <label>{t('map.filter_variation')}
        <select bind:value={tag}>
          <option value="">{t('map.filter_all')}</option>
          {#each TAGS as x (x)}<option value={x}>{t(`variation.${x}`)}</option>{/each}
        </select>
      </label>
      <label class="check"><input type="checkbox" bind:checked={kriOn} onchange={applyKri} />{t('map.kri_layer')}</label>
    </div>

    {#if unitError}<p class="notice" role="status">{unitError}</p>{/if}

    {#if mode === 'place'}
      {#if comparing && compareA}
        <h1 id="panel-heading" tabindex="-1">{t('map.compare')}</h1>
        {#if !selected}<p class="notice">{t('map.compare_hint')}</p>{/if}
        <div class="compare">
          {#each [compareA, selected] as d, i (i)}
            <div>
              {#if d}
                <h2>{placeName(d.unit)}</h2>
                <UnitPanel detail={d} compact />
              {/if}
            </div>
          {/each}
        </div>
        <button class="secondary" onclick={endCompare}>{t('map.compare_end')}</button>
      {:else if selected}
        <h1 id="panel-heading" tabindex="-1">{placeName(selected.unit)}</h1>
        {#if kurdish(selected.unit.kurdish_names, selected.unit.name)}<p class="kn" dir="auto">{kurdish(selected.unit.kurdish_names, selected.unit.name)}</p>{/if}
        <p class="muted">
          {#if selected.unit.province}{placeName(selected.unit.province)} · {/if}{t('map.contributors', { n: selected.unit.contributors })}
        </p>
        {#if selected.unit.public_districts?.length}
          <p>{#each selected.unit.public_districts as d, i (d.id)}{i ? ' · ' : ''}<button class="link" onclick={() => selectUnit(d.id, false)}>{placeName(d)}</button>{/each}</p>
        {/if}
        <div class="row">
          <button class="secondary" onclick={startCompare}>{t('map.compare_pick')}</button>
          <button class="secondary" onclick={() => { selected = null; highlight(); setUrl(); }}>{t('map.back_overview')}</button>
        </div>
        {#if selected.unit.level === 'province' && selected.recordings.length}
          <h2>{t('map.province_aggregate', { province: placeName(selected.unit) })}</h2>
        {/if}
        {#if selected.unit.level === 'district' || selected.recordings.length || !selected.unit.public_districts?.length}
          <UnitPanel detail={selected} />
        {/if}
      {:else}
        <h1 id="panel-heading" tabindex="-1">{t('map.title')}</h1>
        <p>{t('map.intro', { k: stats?.k ?? 3 })}</p>
        <button onclick={random}>{t('map.random')}</button>
        <h2>{t('map.places_list')}</h2>
        {#if !provinces}<p>{t('map.loading')}</p>
        {:else if !publicProvinces.length}<p class="muted">{t('map.no_places')}</p>
        {:else}
          <ul class="places">
            {#each publicProvinces as p (p.id)}
              <li><button class="link" onclick={() => selectUnit(p.id)}>{placeName(p)}</button>
                <span class="muted">{t('map.contributors', { n: p.contributors })}</span></li>
            {/each}
          </ul>
        {/if}
        <div class="legend" aria-hidden="true">
          <span class="swatch scale"></span>{t('map.legend_speakers')}
          <span class="swatch" style:background="var(--map-hidden)"></span>{t('map.legend_hidden', { k: stats?.k ?? 3 })}
        </div>
      {/if}
    {:else}
      <h1 id="panel-heading" tabindex="-1">{t('map.wordmap')}</h1>
      <label for="wm-prompt">{t('map.wordmap_pick')}</label>
      <select id="wm-prompt" bind:value={wordPrompt} onchange={loadWordmap}>
        <option value={null}>—</option>
        {#each prompts as p (p.id)}<option value={p.id} disabled={!p.recordings}>{promptLabel(p)} ({p.recordings})</option>{/each}
      </select>
      {#if wordmap}
        <h2>{t('map.wordmap_legend')}</h2>
        <ul class="legend-list">
          {#each wordmap.groups as g (g.id)}
            <li><span class="swatch" style:background={groupColor(g.id)}></span><span dir="auto">{g.form || g.label}</span></li>
          {/each}
          <li><span class="swatch" style:background={groupColor(null)}></span>{t('map.ungrouped')}</li>
        </ul>
      {/if}
      {#if spellings?.forms.length}
        <h2>{t('map.spellings')}</h2>
        <table>
          <tbody>
            {#each spellings.forms as f, i (i)}
              <tr><td dir="auto" class="form">{f.form}</td><td>{f.recordings}</td>
                <td>{#if f.group}<span class="swatch" style:background={groupColor(f.group)}></span>{/if}</td></tr>
            {/each}
          </tbody>
        </table>
      {/if}
    {/if}
  </aside>
</div>

<style>
  .layout { display: grid; grid-template-columns: 1fr minmax(20rem, 28rem); gap: 1.25rem; height: calc(100vh - 7.5rem); min-height: 32rem; }
  .map { position: relative; min-height: 20rem; border-radius: var(--radius-lg); overflow: hidden; box-shadow: var(--shadow); background: var(--white); }
  .overlay { position: absolute; inset-inline: 1rem; top: 1rem; z-index: 2; }
  .panel { overflow-y: auto; padding: 1.2rem; background: var(--white); border-radius: var(--radius-lg); box-shadow: var(--shadow); }
  .tabs { display: flex; gap: 0.4rem; margin-bottom: 0.8rem; }
  .search input { margin-bottom: 0.5rem; }
  .results ul, .places { list-style: none; padding: 0; margin: 0 0 0.6rem; display: grid; gap: 0.25rem; }
  .results h3 { font-size: 0.85rem; color: var(--muted); margin: 0.4rem 0 0.2rem; }
  .filters { font-size: 0.9rem; }
  .filters label { margin: 0; font-weight: 400; }
  .filters select { width: auto; min-height: 36px; }
  button.link { background: none; border: 0; color: var(--accent); text-decoration: underline; padding: 0; min-height: 0; }
  .compare { display: grid; grid-template-columns: 1fr 1fr; gap: 0.8rem; }
  .compare h2 { font-size: 1.05rem; }
  .kn { font-size: 1.1rem; margin-top: -0.6rem; }
  .legend { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; font-size: 0.85rem; color: var(--muted); margin-top: 1rem; }
  .swatch { display: inline-block; width: 1rem; height: 1rem; border-radius: 3px; vertical-align: middle; margin-inline-end: 0.3rem; }
  .swatch.scale { background: linear-gradient(90deg, #ffc9ae, #e2470f); width: 2.5rem; }
  .legend-list { list-style: none; padding: 0; display: grid; gap: 0.3rem; }
  table { width: 100%; border-collapse: collapse; }
  td { padding: 0.25rem 0.3rem; border-bottom: 1px solid var(--line); }
  .form { font-weight: 600; }
  :global(.map-label) { background: var(--map-label-bg); color: var(--ink); border: 0; border-radius: 4px; padding: 0 0.3rem; min-height: 0; font-size: 0.72rem; color: var(--muted); cursor: default; white-space: nowrap; }
  :global(.map-label.public) { color: var(--fg); font-weight: 700; cursor: pointer; }
  @media (max-width: 52rem) {
    .layout { grid-template-columns: 1fr; height: auto; }
    .map { height: 55vh; }
    .panel { border-inline-start: 0; border-top: 1px solid var(--line); }
  }
</style>
