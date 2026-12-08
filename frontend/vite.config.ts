import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';

// Everything is bundled and self-hosted: no CDN, no external requests.
export default defineConfig({
  plugins: [svelte()],
  server: {
    fs: { allow: ['..'] }, // ../locales
    proxy: { '/api': 'http://localhost:8000', '/media': 'http://localhost:8000' },
  },
  build: {
    target: 'es2020',
    sourcemap: false,
    assetsInlineLimit: 0, // keep fonts as files (strict CSP, caching)
  },
});
