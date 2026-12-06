import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'node:path';

/**
 * Production Content-Security-Policy (injected at build only: the dev server needs inline HMR scripts).
 * frame-ancestors / X-Frame-Options cannot be set from a meta tag — the serving backend adds them.
 */
const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",          // Motion animates via inline style attributes
  "img-src 'self' data: blob:",                 // no remote images (blocks pixel/URL exfiltration)
  "font-src 'self'",
  "connect-src 'self' ws: wss:",
  "frame-src 'self' blob:",                     // PDF preview of the user's own downloaded files
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ');

const cspPlugin = {
  name: 'directact-csp',
  apply: 'build',
  transformIndexHtml(html) {
    return html.replace('<meta charset="UTF-8" />',
      `<meta charset="UTF-8" />\n    <meta http-equiv="Content-Security-Policy" content="${CSP}" />\n    <meta name="referrer" content="no-referrer" />`);
  },
};

export default defineConfig({
  plugins: [react(), tailwindcss(), cspPlugin],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  build: {
    target: 'es2022',
    sourcemap: false,                            // no source maps in the shipped build
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('react-markdown') || id.includes('remark') || id.includes('micromark') ||
                id.includes('mdast') || id.includes('hast') || id.includes('unified') || id.includes('vfile')) return 'markdown';
            if (id.includes('/motion') || id.includes('framer-motion') || id.includes('motion-dom') || id.includes('motion-utils')) return 'motion';
            if (id.includes('react-dom') || id.includes('/react/') || id.includes('react-router') || id.includes('scheduler')) return 'react';
          }
          return undefined;
        },
      },
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
  test: { environment: 'node', include: ['src/**/*.test.js'] },
});
