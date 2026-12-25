import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // During development the page runs on port 5173 and the API on port 8000. This passes API calls on.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
