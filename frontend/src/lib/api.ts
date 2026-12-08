// Same-origin JSON API client. CSRF: Django sets the csrftoken cookie via
// /api/v1/csrf; we send it back in X-CSRFToken. No third-party requests.

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code: string,
  ) {
    super(message);
  }
}

function cookie(name: string): string {
  const m = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
  return m ? decodeURIComponent(m[1]) : '';
}

let csrfReady: Promise<void> | null = null;
export function ensureCsrf(): Promise<void> {
  if (cookie('csrftoken')) return Promise.resolve();
  csrfReady ??= fetch('/api/v1/csrf', { credentials: 'same-origin' }).then(() => undefined);
  return csrfReady;
}

export interface RequestOpts {
  method?: string;
  body?: unknown;
  raw?: BodyInit;
  uploadKey?: string;
  signal?: AbortSignal;
}

export async function api<T>(path: string, opts: RequestOpts = {}): Promise<T> {
  const method = opts.method ?? (opts.body !== undefined ? 'POST' : 'GET');
  const headers: Record<string, string> = {};
  if (method !== 'GET') {
    await ensureCsrf();
    headers['X-CSRFToken'] = cookie('csrftoken');
  }
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  if (opts.raw !== undefined) headers['Content-Type'] = 'application/octet-stream';
  if (opts.uploadKey) headers['Authorization'] = `Upload ${opts.uploadKey}`;
  let res: Response;
  try {
    res = await fetch('/api/v1/' + path, {
      method,
      headers,
      credentials: 'same-origin',
      body: opts.raw ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
      signal: opts.signal,
    });
  } catch (e) {
    throw new ApiError('network', 0, 'network');
  }
  let data: Record<string, unknown> = {};
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    const code = typeof data.error === 'string' ? data.error : 'error';
    const detail = typeof data.detail === 'string' ? data.detail : res.statusText;
    throw new ApiError(detail, res.status, code);
  }
  return data as T;
}

// --- API types -------------------------------------------------------------

export type Texts = Record<string, string>;

export interface Variety {
  code: string;
  names: Texts;
  script: string;
  direction: 'ltr' | 'rtl';
  active: boolean;
}

export interface PublicConfig {
  operator_name: string;
  contact_email: string;
  dataset_license: string;
  k_min_contributors?: number;
  repository_url?: string;
  varieties: Variety[];
}

export interface Country {
  code: string;
  names: Texts;
  level1_terms: Texts;
  level2_terms: Texts;
}

export interface Unit {
  id: string;
  official_name: string;
  official_name_latin: string;
  names?: Record<string, string>;
  kurdish_names: { variety: string; script: string; name: string }[];
  focus: boolean;
}

export interface Prompt {
  id: number;
  code: string;
  type: 'read' | 'elicit';
  text: string;
  meaning: Texts;
  situation: Texts;
  reader_notes: string;
  concept: string | null;
  concept_description: Texts;
  picture: string | null;
  picture_alt: Texts;
  min_duration_ms: number | null;
  max_duration_ms: number | null;
}

export interface Session {
  prompt_set: string;
  prompts: Prompt[];
  topics: { code: string; texts: Texts }[];
}

export interface Consent {
  version: string;
  language: string;
  fallback: boolean;
  text: string;
}

// --- Map API types -----------------------------------------------------------

export interface KurdishName { variety: string; script: string; name: string }

export interface UnitProps {
  id: string;
  name: string;
  name_latin: string;
  names?: Record<string, string>;
  kurdish_names: KurdishName[];
  public: boolean;
  contributors: number;
  centroid: [number, number];
  country?: string;
  province?: string;
  focus?: boolean;
}

export interface FC {
  type: 'FeatureCollection';
  features: { type: 'Feature'; id: string; geometry: unknown; properties: UnitProps }[];
}

export interface MapRecording {
  id: string;
  kind: 'prompt' | 'free_speech';
  prompt: number | null;
  topic: string;
  audio: string;
  duration_ms: number | null;
  local_alternative: boolean;
  written_form: string;
  script: string;
  transcript: string;
  standard: string;
  gloss: string;
  tags: string[];
  variant_group: { id: number; label: string; form: string } | null;
  level: 'district' | 'province';
  place: string;
}

export interface MapPrompt {
  id: number;
  code: string;
  type: 'read' | 'elicit';
  text: string;
  meaning: Texts;
  concept_description: Texts;
  recordings?: number;
  variety?: string;
}

export interface UnitDetail {
  unit: {
    id: string;
    name: string;
    names?: Record<string, string>;
    kurdish_names: KurdishName[];
    level: 'district' | 'province';
    contributors: number;
    province?: { id: string; name: string; names?: Record<string, string>; kurdish_names: KurdishName[] };
    public_districts?: { id: string; name: string; names?: Record<string, string>; contributors: number }[];
  };
  prompts: MapPrompt[];
  recordings: MapRecording[];
}

export interface WordMap {
  prompt: MapPrompt;
  groups: { id: number; label: string; form: string }[];
  units: { unit: string; groups: { group: number | null; recordings: number }[]; dominant: number | null }[];
}

export interface Spellings {
  prompt: MapPrompt;
  forms: { form: string; script: string; group: number | null; group_label: string | null; recordings: number }[];
}

export interface SearchResult {
  places: { id: string; name: string; names?: Record<string, string>; level: string; public: boolean; province?: string }[];
  prompts: { id: number; code: string; text: string }[];
  forms: { prompt: number; form: string; recordings: number }[];
}

export interface MapStats { k: number; kri_provinces: string[]; basemap_style_url: string }
