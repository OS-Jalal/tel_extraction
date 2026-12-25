import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';

// One classic script and one stylesheet, so the same build also runs from a page opened from disk.
export default defineConfig({
  plugins: [svelte()],
  define: { 'process.env.NODE_ENV': '"production"' },
  build: {
    outDir: '../tel_extraction/web',
    emptyOutDir: true,
    copyPublicDir: true,
    lib: { entry: 'src/main.ts', formats: ['iife'], name: 'TelExtraction', fileName: () => 'app.js', cssFileName: 'app' },
  },
  test: { include: ['src/**/*.test.ts'] },
});
