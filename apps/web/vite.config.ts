import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The frontend always calls the API same-origin (relative /api, /health).
// In development Vite proxies those paths to the backend on :8000; in the
// packaged app the backend serves the built UI itself, so no proxy (and
// no CORS) is involved.
const proxy = {
  '/api': 'http://127.0.0.1:8000',
  '/health': 'http://127.0.0.1:8000',
};

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5173, proxy },
  preview: { host: '127.0.0.1', port: 4173, proxy },
});
