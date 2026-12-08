// Minimal history router: a handful of fixed routes, no dependency.
export const route = $state({ path: location.pathname, hash: location.hash });

export function navigate(to: string, replace = false): void {
  const url = new URL(to, location.origin);
  if (url.pathname === route.path && url.hash === route.hash) return;
  history[replace ? 'replaceState' : 'pushState']({}, '', url);
  route.path = url.pathname;
  route.hash = url.hash;
  window.scrollTo(0, 0);
  // Move focus to the main heading for screen readers.
  queueMicrotask(() => document.querySelector<HTMLElement>('main h1')?.focus());
}

addEventListener('popstate', () => {
  route.path = location.pathname;
  route.hash = location.hash;
});

/** Intercept same-origin <a> clicks so navigation stays in the SPA. */
export function interceptLinks(root: HTMLElement): void {
  root.addEventListener('click', (e) => {
    const a = (e.target as HTMLElement).closest('a');
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return;
    if (a.target || a.hasAttribute('download') || a.origin !== location.origin) return;
    if (/^\/(api|admin|validate|static|media)\//.test(a.pathname)) return;
    e.preventDefault();
    navigate(a.pathname + a.search + a.hash);
  });
}
