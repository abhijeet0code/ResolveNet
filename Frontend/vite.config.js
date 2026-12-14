import { defineConfig, loadEnv } from 'vite'
import process from 'node:process'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { resolveDevProxyTarget } from './src/config/resolveApiBaseUrl.js'

const DEV_HOST = '127.0.0.1'
const DEV_PORT = 5173

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiProxyTarget = resolveDevProxyTarget(env.VITE_API_PROXY_TARGET)

  return {
    plugins: [react(), tailwindcss()],
    // Vite's local server is deliberately plain HTTP. Do not configure TLS
    // certificates here; browser HMR must also use an unencrypted WS socket.
    server: {
      host: DEV_HOST,
      port: DEV_PORT,
      strictPort: true,
      origin: `http://${DEV_HOST}:${DEV_PORT}`,
      hmr: {
        protocol: 'ws',
        host: DEV_HOST,
        clientPort: DEV_PORT,
      },
      // Browser requests stay same-origin; Vite forwards /api to Django over HTTP.
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
