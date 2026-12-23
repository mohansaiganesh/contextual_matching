import { useEffect, useId, useRef, useState } from 'react'
import { readText } from './api.js'
import Cross from './Cross.jsx'
import FileName from './FileName.jsx'
import { isPdf, isText } from './files.js'

const LOADING = { state: 'loading' }

function ResumeText({ file }) {
  const [content, setContent] = useState(LOADING)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    setContent(LOADING)
    const reading = isText(file)
      ? file.text().catch(() => {
          throw new Error(`${file.name}: the file could not be read. Add it again.`)
        })
      : readText(file, signal)
    reading
      .then((text) => !signal.aborted && setContent({ state: 'done', text: text.trim() }))
      .catch(
        (error) => !signal.aborted && setContent({ state: 'error', message: error.message }),
      )
    return () => controller.abort()
  }, [file])

  if (content.state === 'error') {
    return (
      <p className="view-message field-error" role="alert">
        {content.message}
      </p>
    )
  }
  if (content.state === 'loading') {
    return (
      <p className="view-message quiet" role="status">
        Reading the file…
      </p>
    )
  }
  if (content.text === '') return <p className="view-message quiet">This file has no text.</p>
  return (
    <div className="view-paper">
      <p>{content.text}</p>
    </div>
  )
}

function PdfPages({ file }) {
  const [url, setUrl] = useState(null)
  useEffect(() => {
    // Always typed as a PDF, so a renamed web page cannot run here.
    const created = URL.createObjectURL(new Blob([file], { type: 'application/pdf' }))
    setUrl(created)
    return () => URL.revokeObjectURL(created)
  }, [file])
  return url && <iframe src={url} title={file.name} />
}

/** One resume in full. A PDF keeps its layout if the browser can show it; the rest is text. */
export default function ResumeView({ file, onClose }) {
  const dialog = useRef(null)
  const title = useId()
  const pages = isPdf(file) && navigator.pdfViewerEnabled

  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className={pages ? 'view pages' : 'view'}
      aria-labelledby={title}
      // A click outside closes it too.
      closedby="any"
      onClose={onClose}
    >
      <div className="view-head">
        <h2 id={title}>
          <FileName name={file.name} />
        </h2>
        <button
          type="button"
          className="close"
          aria-label="Close"
          title="Close"
          onClick={() => dialog.current.close()}
        >
          <Cross />
        </button>
      </div>
      {pages ? <PdfPages file={file} /> : <ResumeText file={file} />}
    </dialog>
  )
}
