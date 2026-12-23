import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 4310,
    // npm run dev expects the BFF (npm start) on 4300.
    proxy: { '/api': { target: 'http://127.0.0.1:4300', changeOrigin: true, headers: { origin: 'http://127.0.0.1:4300' } } },
  },
});
