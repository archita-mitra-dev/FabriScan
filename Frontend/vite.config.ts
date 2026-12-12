import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import path from 'path';
import { fileURLToPath } from 'url';

const frontendDir = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [
    tailwindcss(),
    react(),
  ],
  resolve: {
    dedupe: ['onnxruntime-web'],
    alias: {
      '@': path.resolve(frontendDir, './src'),
    },
  },
  server: {
    port: 3000,
    host: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
      },
    },
    fs: {
      allow: [
        path.resolve(frontendDir, '.'),
        path.resolve(frontendDir, '..'),
      ],
    },
    watch: {
      usePolling: true,
      interval: 1000,
    },
  },
  worker: {
    format: 'es',
  },
});
