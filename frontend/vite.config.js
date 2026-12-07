import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const proxy = { '/api': env.NASAQ_DEV_API || 'http://127.0.0.1:8000' }

  return {
    plugins: [react()],
    // Inline the woff2 fonts (about 96 KB) into the CSS so the Arabic font never depends on
    // separate font requests (they failed on long Windows paths); .woff stays as a legacy file.
    build: { assetsInlineLimit: filePath => (filePath.endsWith('.woff2') ? true : undefined) },
    server: { proxy },
    preview: { proxy },
  }
})
