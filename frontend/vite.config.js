import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  base: '/gpx/',
  server: { host: true, port: 5173 },
  build: { outDir: 'dist', license: { fileName: 'THIRD-PARTY.md' } }
})
