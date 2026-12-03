import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { checkReadability } from './tools/readability';

export default defineConfig({
  plugins: [react(), {
    name: 'dacia-readable-ui',
    buildStart() { checkReadability(); },
    handleHotUpdate({ file }) {
      if (!/[/\\](?:node_modules|dist)[/\\]/.test(file) && /\.(?:css|[cm]?[jt]sx?|html|svg)$/.test(file)) checkReadability();
    },
  }],
  server: {
    proxy: {
      '/api': {
        target: process.env.DACIA_API_TARGET ?? 'http://127.0.0.1:8080',
        changeOrigin: true,
      },
    },
  },
});
