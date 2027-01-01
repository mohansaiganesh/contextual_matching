import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { readStoredFile } from './api.js'
import { isStored } from './files.js'

const SIZES = [1, 1.25, 1.5, 2, 2.5, 3]
// At 100%, a page is as wide as the window allows, but not wider than this.
const MAX_WIDTH = 56 * 16
// While the window is being resized, the old drawing is stretched.
const SETTLE_MS = 150

const PROBLEMS = {
  PasswordException: 'This PDF has a password. Open it in a new tab to type it.',
  InvalidPDFException: 'This PDF is damaged and cannot be shown. Save it again and add it once more.',
}

/** One page. It is drawn while it is near the visible part, and keeps its place all the time. */
function PdfPage({ pdf, drawPage, number, width, ratio, scroller }) {
  const box = useRef(null)
  const content = useRef(null)
  const [near, setNear] = useState(false)
  const [ownRatio, setOwnRatio] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), {
      root: scroller.current,
      rootMargin: '100% 0px',
    })
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [scroller])

  useEffect(() => {
    if (!near) {
      // Gives the memory of the drawing back.
      content.current.replaceChildren()
      return undefined
    }
    const controller = new AbortController()
    const { signal } = controller
    const draw = async () => {
      const page = await pdf.getPage(number)
      if (signal.aborted) return
      const { width: across, height: down } = page.getViewport({ scale: 1 })
      setOwnRatio(across / down)
      await drawPage(page, content.current, width, signal)
      if (!signal.aborted) setFailed(false)
    }
    const timer = setTimeout(
      () => draw().catch(() => !signal.aborted && setFailed(true)),
      content.current.hasChildNodes() ? SETTLE_MS : 0,
    )
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [pdf, drawPage, number, width, near])

  return (
    <div
      ref={box}
      className="pdf-page"
      role="group"
      aria-label={`Page ${number} of ${pdf.numPages}`}
      style={{ width, aspectRatio: ownRatio ?? ratio }}
    >
      <div ref={content} />
      {failed && <p>This page could not be drawn. Open the PDF in a new tab.</p>}
    </div>
  )
}

/**
 * All pages below each other. When the size changes, the middle of the visible part stays in place,
 * or the start of the first page if that is what shows.
 */
function Pages({ name, document: { pdf, drawPage, ratio }, size }) {
  const scroller = useRef(null)
  const [available, setAvailable] = useState(null)
  const width = available && Math.round(Math.min(available, MAX_WIDTH) * size)
  const before = useRef(null)

  useLayoutEffect(() => {
    const measure = () => {
      const { paddingLeft, paddingRight } = getComputedStyle(scroller.current)
      const space = parseFloat(paddingLeft) + parseFloat(paddingRight)
      setAvailable(Math.max(1, scroller.current.clientWidth - space))
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(scroller.current)
    return () => observer.disconnect()
  }, [])

  useLayoutEffect(() => {
    const { current: box } = scroller
    if (before.current && width) {
      const grown = width / before.current
      const keep = (start, visible) => (start + visible / 2) * grown - visible / 2
      const top = box.scrollTop === 0 ? 0 : keep(box.scrollTop, box.clientHeight)
      box.scrollTo(keep(box.scrollLeft, box.clientWidth), top)
    }
    before.current = width
  }, [width])

  useEffect(() => {
    // So that the arrow keys scroll the pages, unless something else was chosen meanwhile.
    const { activeElement } = document
    if (activeElement?.matches('.close, dialog')) scroller.current.focus({ preventScroll: true })
  }, [])

  return (
    <section ref={scroller} className="pdf-pages" aria-label={`Pages of ${name}`} tabIndex={0}>
      <div style={{ '--size': size }}>
        {width &&
          Array.from({ length: pdf.numPages }, (_, index) => (
            <PdfPage
              key={index}
              pdf={pdf}
              drawPage={drawPage}
              number={index + 1}
              width={width}
              ratio={ratio}
              scroller={scroller}
            />
          ))}
      </div>
    </section>
  )
}

function SizeButton({ label, path, unavailable, onPress }) {
  return (
    <button
      type="button"
      className="secondary"
      aria-label={label}
      title={label}
      aria-disabled={unavailable}
      onClick={() => !unavailable && onPress()}
    >
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        <path d={path} stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    </button>
  )
}

/**
 * The pages of a PDF, drawn by PDF.js and not by the viewer of the browser: a phone may have none,
 * and Chrome draws its own too small while it imitates a phone. `tools` is the element that gets
 * the buttons.
 */
export default function PdfPages({ file, tools }) {
  const [url, setUrl] = useState(null)
  const [opened, setOpened] = useState(null)
  const [error, setError] = useState(null)
  const [step, setStep] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    let created = null
    let task = null
    const open = async () => {
      const content = isStored(file) ? await readStoredFile(file, signal) : file
      if (signal.aborted) return
      // Always typed as a PDF, so a renamed web page cannot run in the new tab.
      created = URL.createObjectURL(new Blob([content], { type: 'application/pdf' }))
      setUrl(created)
      const [{ openPdf, drawPage }, data] = await Promise.all([
        import('./pdf.js'),
        content.arrayBuffer(),
      ])
      if (signal.aborted) return
      task = openPdf(new Uint8Array(data))
      const pdf = await task.promise
      const first = (await pdf.getPage(1)).getViewport({ scale: 1 })
      if (!signal.aborted) setOpened({ pdf, drawPage, ratio: first.width / first.height })
    }
    open().catch((problem) => {
      if (signal.aborted) return
      const other = created ? 'The pages could not be shown. Open the PDF in a new tab.' : null
      setError(PROBLEMS[problem.name] ?? other ?? problem.message)
    })
    return () => {
      controller.abort()
      task?.destroy()
      if (created) URL.revokeObjectURL(created)
      setOpened(null)
      setError(null)
    }
  }, [file])

  const buttons = (
    <>
      {opened && (
        <div className="pdf-size" role="group" aria-label="Size of the pages">
          <SizeButton
            label="Smaller"
            path="M3 8h10"
            unavailable={step === 0}
            onPress={() => setStep(step - 1)}
          />
          <span role="status">{SIZES[step] * 100}%</span>
          <SizeButton
            label="Larger"
            path="M3 8h10M8 3v10"
            unavailable={step === SIZES.length - 1}
            onPress={() => setStep(step + 1)}
          />
        </div>
      )}
      {url && (
        <a className="secondary" href={url} target="_blank" rel="noreferrer">
          Open in a new tab
        </a>
      )}
    </>
  )
  return (
    <>
      {tools && createPortal(buttons, tools)}
      {error ? (
        <p className="view-message field-error" role="alert">
          {error}
        </p>
      ) : opened ? (
        <Pages name={file.name} document={opened} size={SIZES[step]} />
      ) : (
        <p className="view-message quiet" role="status">
          Reading the file…
        </p>
      )}
    </>
  )
}
