import { defineConfig, loadEnv } from 'vite'
import process from 'node:process'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolveDevProxyTarget } from './src/config/resolveApiBaseUrl.js'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiProxyTarget = resolveDevProxyTarget(env.VITE_API_PROXY_TARGET)

  return {
    plugins: [react(), tailwindcss()],
    // Keep browser requests same-origin; Vite forwards API calls to Django in dev.
    // Validate HTTP/loopback so an HTTPS .env value cannot send TLS to runserver.
    server: {
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
