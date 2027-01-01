// PDF.js is large, so PdfPages.jsx imports this file only when a PDF is opened.
import { getDocument, GlobalWorkerOptions, PDFWorker, TextLayer } from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

GlobalWorkerOptions.workerSrc = workerUrl

// web/vite.config.js puts these files there.
const files = (folder) => new URL(`/pdfjs/${folder}/`, window.location.href).href

// A canvas of more pixels than this can stay empty on a phone.
const MAX_PIXELS = 16_000_000

let worker

/** Starts to read a PDF. Its `promise` gives the document, and `destroy` frees everything again. */
export function openPdf(data) {
  worker ??= new PDFWorker()
  return getDocument({
    data,
    worker,
    cMapUrl: files('cmaps'),
    standardFontDataUrl: files('standard_fonts'),
    wasmUrl: files('wasm'),
    iccUrl: files('iccs'),
  })
}

/**
 * Draws a page `width` CSS pixels wide, sharp on this screen, with a layer of text that can be
 * selected. Puts both into `element` once they are ready, so that an older drawing stays until then.
 * Stops when `signal` is aborted.
 */
export async function drawPage(page, element, width, signal) {
  const original = page.getViewport({ scale: 1 })
  const viewport = page.getViewport({ scale: width / original.width })
  const pixels = Math.min(
    window.devicePixelRatio,
    Math.sqrt(MAX_PIXELS / (viewport.width * viewport.height)),
  )
  const canvas = document.createElement('canvas')
  canvas.width = Math.floor(viewport.width * pixels)
  canvas.height = Math.floor(viewport.height * pixels)
  const layer = document.createElement('div')
  layer.className = 'pdf-text'
  // The library gives the layer its size and the size of its letters in this unit.
  layer.style.setProperty('--total-scale-factor', viewport.scale * viewport.userUnit)

  const drawing = page.render({
    canvas,
    viewport,
    transform: [pixels, 0, 0, pixels, 0, 0],
  })
  const text = new TextLayer({
    textContentSource: page.streamTextContent(),
    container: layer,
    viewport,
  })
  const stop = () => {
    drawing.cancel()
    text.cancel()
  }
  signal.addEventListener('abort', stop)
  try {
    // A page without its text layer can still be read.
    await Promise.all([drawing.promise, text.render().catch(() => {})])
    if (!signal.aborted) element.replaceChildren(canvas, layer)
  } finally {
    signal.removeEventListener('abort', stop)
  }
}
