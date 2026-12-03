import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // В разработке запросы /api уходят на FastAPI. На Vercel фронтенд и API на одном домене.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
