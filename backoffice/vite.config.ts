import path from 'path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// En développement, /api, /media et /static (icônes des catégories) sont relayés vers Django (manage.py runserver sur le port 8000).
// En production, le build est servi sous /backoffice/ par Caddy, sur le même domaine que l'API.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/backoffice/' : '/',
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  // Outil interne chargé une fois par session : un seul fichier JS de 175 Ko compressé reste raisonnable.
  build: { chunkSizeWarningLimit: 600 },
  server: {
    host: true,
    port: 5173,
    // changeOrigin à false : Django voit l'hôte localhost:5173 et ses adresses absolues (photos, icônes)
    // repassent par ce relais.
    proxy: Object.fromEntries(
      ['/api', '/media', '/static'].map((prefix) => [prefix, { target: 'http://127.0.0.1:8000', changeOrigin: false }]),
    ),
  },
}))
