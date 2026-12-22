import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // Used only by "npm run dev". In containers nginx does this job.
  server: { proxy: { '/api': 'http://localhost:5000' } },
});
