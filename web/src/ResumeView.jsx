import { useEffect, useId, useRef, useState } from 'react'
import { explainResume, readStoredFile, readStoredText, readText } from './api.js'
import Cross from './Cross.jsx'
import FileName from './FileName.jsx'
import { isPdf, isStored, isText } from './files.js'
import MarkedText from './MarkedText.jsx'
import Reason from './Reason.jsx'

const LOADING = { state: 'loading' }

const NO_WORDS = new Set()

/** Without the empty lines at the start and end of a file. */
function trimPassages(passages) {
  const first = passages.findIndex(({ text }) => text.trim() !== '')
  const last = passages.findLastIndex(({ text }) => text.trim() !== '')
  return passages.slice(first, last + 1).map((passage, index, { length }) => {
    let { text } = passage
    if (index === 0) text = text.trimStart()
    if (index === length - 1) text = text.trimEnd()
    return { ...passage, text }
  })
}

/** The passages of a ranked resume, or how far that is. Nothing to do without a meaning score. */
function useMeaning(file, reason) {
  const jobDescription = reason?.result.semantic_score == null ? null : reason.jobDescription
  const [meaning, setMeaning] = useState(LOADING)
  useEffect(() => {
    if (jobDescription === null) return undefined
    const controller = new AbortController()
    const { signal } = controller
    setMeaning(LOADING)
    explainResume(file, jobDescription, signal)
      .then((found) => {
        if (signal.aborted) return
        const state = found.some(({ strength }) => strength > 0) ? 'found' : 'none'
        setMeaning({ state, passages: trimPassages(found) })
      })
      .catch((error) => !signal.aborted && setMeaning({ state: 'error', message: error.message }))
    return () => controller.abort()
  }, [file, jobDescription])
  return meaning
}

/** `reason` holds the result of a ranking and its job description. Without it, nothing is marked. */
function ResumeText({ file, reason }) {
  const meaning = useMeaning(file, reason)
  const [shown, setShown] = useState({ keyword: true, meaning: true })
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
  const passages =
    shown.meaning && meaning.passages ? meaning.passages : [{ text: content.text, strength: 0 }]
  const keywords =
    reason && shown.keyword
      ? new Set(reason.result.words.map(({ word }) => word.toLowerCase()))
      : NO_WORDS
  return (
    <>
      {reason && (
        <Reason
          result={reason.result}
          meaning={meaning}
          shown={shown}
          onSwitch={(kind) => setShown((now) => ({ ...now, [kind]: !now[kind] }))}
        />
      )}
      <div className="view-paper">
        <p>
          <MarkedText passages={passages} keywords={keywords} />
        </p>
      </div>
    </>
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

function PageSwitch({ original, onChange }) {
  return (
    <div className="view-switch">
      <div className="segments" role="group" aria-label="Show this resume as">
        <button type="button" aria-pressed={!original} onClick={() => onChange(false)}>
          Marked text
        </button>
        <button type="button" aria-pressed={original} onClick={() => onChange(true)}>
          Original
        </button>
      </div>
    </div>
  )
}

/**
 * One resume in full. After a ranking it is text with marks that show why it ranks there. A PDF
 * keeps its layout if the browser can show it, after a ranking on request.
 */
export default function ResumeView({ file, reason, onClose, onDelete }) {
  const dialog = useRef(null)
  const close = useRef(null)
  const title = useId()
  const [original, setOriginal] = useState(false)
  const hasPages = isPdf(file) && navigator.pdfViewerEnabled
  const pages = hasPages && (original || !reason)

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
      {hasPages && reason && <PageSwitch original={original} onChange={setOriginal} />}
      {pages ? <PdfPages file={file} /> : <ResumeText file={file} reason={reason} />}
    </dialog>
  )
}
