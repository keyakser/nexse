// Light/dark theme. With no saved choice the system setting applies (pure CSS,
// so there is no flash); a saved choice sets data-theme on <html>.
export type ThemeChoice = 'light' | 'dark';
const KEY = 'nexse.theme';
const media = typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)') : null;

function saved(): ThemeChoice | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === 'light' || v === 'dark' ? v : null;
  } catch {
    return null;
  }
}

export const theme = $state({ choice: saved(), system: media?.matches ? 'dark' : 'light' as ThemeChoice });

export function isDark(): boolean {
  return (theme.choice ?? theme.system) === 'dark';
}

function apply(): void {
  const root = document.documentElement;
  if (theme.choice) root.dataset.theme = theme.choice;
  else delete root.dataset.theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', isDark() ? '#111111' : '#f2f2f2');
}

export function initTheme(): void {
  apply();
  media?.addEventListener('change', (e) => {
    theme.system = e.matches ? 'dark' : 'light';
    apply();
  });
}

export function toggleTheme(): void {
  const next: ThemeChoice = isDark() ? 'light' : 'dark';
  // Back to "follow the system" when the choice equals the system setting.
  theme.choice = next === theme.system ? null : next;
  try {
    if (theme.choice) localStorage.setItem(KEY, theme.choice);
    else localStorage.removeItem(KEY);
  } catch {
    /* private mode: choice lasts for this page only */
  }
  apply();
}

/** Current value of a CSS custom property (for MapLibre paint, which can't read CSS). */
export function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
