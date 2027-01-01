import { readdirSync, readFileSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// What PDF.js reads by name when a PDF needs it: character maps, fonts, decoders and a color profile.
const PDF_FOLDERS = ['cmaps', 'standard_fonts', 'wasm', 'iccs']
const PACKAGE = new URL('./node_modules/pdfjs-dist/', import.meta.url)

/** Serves these files under /pdfjs/, so that nothing comes from another website. */
function pdfFiles() {
  const files = PDF_FOLDERS.flatMap((folder) =>
    readdirSync(new URL(folder, PACKAGE))
      // The engine for scripts inside a PDF, which the page never runs.
      .filter((name) => !name.startsWith('quickjs'))
      .map((name) => `${folder}/${name}`),
  )
  const read = (file) => readFileSync(new URL(file, PACKAGE))
  return {
    name: 'pdf-files',
    configureServer(server) {
      server.middlewares.use('/pdfjs/', (request, response, next) => {
        const file = request.url.slice(1)
        if (!files.includes(file)) return next()
        if (file.endsWith('.js')) response.setHeader('Content-Type', 'text/javascript')
        if (file.endsWith('.wasm')) response.setHeader('Content-Type', 'application/wasm')
        response.end(read(file))
      })
    },
    generateBundle() {
      for (const file of files) {
        this.emitFile({ type: 'asset', fileName: `pdfjs/${file}`, source: read(file) })
      }
    },
  }
}

export default defineConfig({
  plugins: [react(), pdfFiles()],
  server: {
    // `cmatch serve` provides the API while the page runs with hot reload.
    proxy: { '/api': 'http://127.0.0.1:8001' },
    // The sample texts live in ../references.
    fs: { allow: ['..'] },
  },
})
