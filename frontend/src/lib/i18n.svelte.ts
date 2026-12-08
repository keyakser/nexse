// UI translations from /locales/*.json (bundled, nothing fetched at runtime).
// Missing or [TRANSLATION_NEEDED] strings fall back to English. kmr/ckb/zza/ar/fa
// are machine drafts awaiting native review (locales/README.md, ADR 0009).
import en from '../../../locales/en.json';

export const PLACEHOLDER = '[TRANSLATION_NEEDED]';
export const UI_LANGS = ['kmr', 'tr', 'en', 'ckb', 'zza', 'ar', 'fa'] as const;
export type Lang = (typeof UI_LANGS)[number];
export const RTL: ReadonlySet<string> = new Set(['ckb', 'ar', 'fa']);

type Dict = Record<string, string>;
const loaders = import.meta.glob<Dict>('../../../locales/*.json', { import: 'default' });
const STORAGE_KEY = 'nexse.lang';

function initial(): Lang {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved && (UI_LANGS as readonly string[]).includes(saved)) return saved as Lang;
  for (const l of navigator.languages ?? []) {
    const base = l.toLowerCase().split('-')[0];
    if ((UI_LANGS as readonly string[]).includes(base)) return base as Lang;
  }
  return 'en';
}

export const i18n = $state({ lang: 'en' as Lang, dict: en as Dict });

export function usable(s: string | undefined): s is string {
  return !!s && !s.includes(PLACEHOLDER);
}

/** Format `{name}` placeholders. Unknown placeholders are left visible. */
export function format(s: string, vars: Record<string, string | number> = {}): string {
  return s.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m));
}

export function t(key: string, vars?: Record<string, string | number>): string {
  const own = i18n.dict[key];
  const s = usable(own) ? own : (en as Dict)[key] ?? key;
  return format(s, vars);
}

/** Pick the best string from a {lang: text} map coming from the API. */
export function pick(texts: Record<string, string> | undefined, fallback = ''): string {
  if (!texts) return fallback;
  for (const l of [i18n.lang, 'en']) if (usable(texts[l])) return texts[l];
  const any = Object.values(texts).find(usable);
  return any ?? fallback;
}

export async function setLang(lang: Lang): Promise<void> {
  const path = `../../../locales/${lang}.json`;
  const dict = lang === 'en' ? (en as Dict) : await loaders[path]();
  i18n.lang = lang;
  i18n.dict = dict;
  localStorage.setItem(STORAGE_KEY, lang);
  document.documentElement.lang = lang;
  document.documentElement.dir = RTL.has(lang) ? 'rtl' : 'ltr';
}

export function initI18n(): Promise<void> {
  return setLang(initial());
}

/** A place's name in the UI language; else its Kurmanji name; else its official name. */
export function placeName(u: { name?: string; names?: Record<string, string> } | null | undefined, fallback = ''): string {
  return u?.names?.[i18n.lang] || u?.names?.kmr || u?.name || fallback;
}

/** Other names of a place (official name, Kurdish names), without the one shown. */
export function otherNames(
  u: { name?: string; names?: Record<string, string>; kurdish_names?: { name: string }[] } | null | undefined,
): string {
  if (!u) return '';
  const shown = placeName(u);
  const all = [u.name ?? '', ...(u.kurdish_names ?? []).map((n) => n.name)];
  return [...new Set(all)].filter((n) => n && n !== shown).join(' / ');
}
