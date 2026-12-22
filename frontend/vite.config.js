import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  // Своя обёртка над JSX переводит тексты интерфейса: см. src/i18n.
  plugins: [react({ jsxImportSource: '@i18n' })],
  resolve: {
    alias: [
      { find: /^@i18n\/(.*)$/, replacement: `${fileURLToPath(new URL('./src/i18n/', import.meta.url))}$1.js` },
    ],
  },
  server: {
    port: 5173,
    // В разработке запросы /api уходят на FastAPI. На Vercel фронтенд и API на одном домене.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
