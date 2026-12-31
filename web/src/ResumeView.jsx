import { useEffect, useId, useRef, useState } from 'react'
import { readStoredFile, readStoredText, readText } from './api.js'
import Cross from './Cross.jsx'
import FileName from './FileName.jsx'
import { isPdf, isStored, isText } from './files.js'

const LOADING = { state: 'loading' }

function ResumeText({ file }) {
  const [content, setContent] = useState(LOADING)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    setContent(LOADING)
    const reading = isStored(file)
      ? readStoredText(file, signal)
      : isText(file)
        ? file.text().catch(() => {
            throw new Error(`${file.name}: the file could not be read. Add it again.`)
          })
        : readText(file, signal)
    reading
      .then((text) => !signal.aborted && setContent({ state: 'done', text: text.trim() }))
      .catch((error) => !signal.aborted && setContent({ state: 'error', message: error.message }))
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
  const [error, setError] = useState(null)
  useEffect(() => {
    const controller = new AbortController()
    let created = null
    const loading = isStored(file) ? readStoredFile(file, controller.signal) : Promise.resolve(file)
    loading
      .then((content) => {
        if (controller.signal.aborted) return
        // Always typed as a PDF, so a renamed web page cannot run here.
        created = URL.createObjectURL(new Blob([content], { type: 'application/pdf' }))
        setUrl(created)
      })
      .catch((problem) => !controller.signal.aborted && setError(problem.message))
    return () => {
      controller.abort()
      if (created) URL.revokeObjectURL(created)
    }
  }, [file])
  if (error) {
    return (
      <p className="view-message field-error" role="alert">
        {error}
      </p>
    )
  }
  return url && <iframe src={url} title={file.name} />
}

/** Asks once more, because a resume that is deleted from a pool does not come back. */
function DeleteButton({ onDelete }) {
  const [state, setState] = useState('idle')
  const press = () => {
    if (state === 'deleting') return
    if (state === 'idle' || state === 'failed') {
      setState('asking')
      return
    }
    setState('deleting')
    onDelete().catch(() => setState('failed'))
  }
  const labels = {
    idle: 'Delete',
    asking: 'Delete for good',
    deleting: 'Deleting…',
    failed: 'Not deleted. Try again',
  }
  return (
    <button
      type="button"
      className={state === 'asking' ? 'secondary danger' : 'secondary'}
      aria-disabled={state === 'deleting'}
      onClick={press}
    >
      {labels[state]}
    </button>
  )
}

/** One resume in full. A PDF keeps its layout if the browser can show it; the rest is text. */
export default function ResumeView({ file, onClose, onDelete }) {
  const dialog = useRef(null)
  const close = useRef(null)
  const title = useId()
  const pages = isPdf(file) && navigator.pdfViewerEnabled

  useEffect(() => {
    if (dialog.current.open) return
    dialog.current.showModal()
    // It would otherwise start on Delete.
    close.current.focus()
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
        <div className="view-actions">
          {onDelete && <DeleteButton onDelete={onDelete} />}
          <button
            ref={close}
            type="button"
            className="close"
            aria-label="Close"
            title="Close"
            onClick={() => dialog.current.close()}
          >
            <Cross />
          </button>
        </div>
      </div>
      {pages ? <PdfPages file={file} /> : <ResumeText file={file} />}
    </dialog>
  )
}
