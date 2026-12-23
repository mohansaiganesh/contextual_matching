import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // `cmatch serve` provides the API while the page runs with hot reload.
    proxy: { '/api': 'http://127.0.0.1:8000' },
    // The sample texts live in ../references.
    fs: { allow: ['..'] },
  },
})
