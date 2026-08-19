import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  // MapLibre is isolated in a lazy route chunk, so its larger vendor bundle does not block the shell.
  build: { chunkSizeWarningLimit: 1100 },
})
