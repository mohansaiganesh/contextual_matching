import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { getHealth, rankResumes } from './api.js'
import { fileProblem, MAX_FILES } from './files.js'
import ResumeList, { EmptyList } from './ResumeList.jsx'
import { createSampleFiles, sampleJobDescription } from './samples.js'
import { Mark } from './ScoreScale.jsx'
import ThemeControl from './ThemeControl.jsx'

const MAX_DESCRIPTION_CHARS = 20000
// With fewer resumes, keyword matching cannot tell which words are distinctive.
const MIN_KEYWORD_RESUMES = 3

const IDLE = { state: 'idle' }

/**
 * Apply a state change and let the rows slide to their new places. Not while a resume is open: the
 * moving rows would be drawn in front of it.
 */
function moveRows(change) {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const covered = document.querySelector('dialog[open]') !== null
  if (still || covered || !document.startViewTransition) flushSync(change)
  else document.startViewTransition(() => flushSync(change))
}

function hintFor({ status, usable }) {
  if (status.state === 'loading') return 'The first run also loads the model.'
  if (status.state === 'done') return ''
  if (usable.length < MIN_KEYWORD_RESUMES) return 'Keyword matching needs at least three resumes.'
  return ''
}

/** What stops these files from being ranked, or null. */
function filesProblem(usable) {
  if (usable.length === 0) return 'None of these files can be ranked. Add a TXT, PDF or DOCX resume.'
  if (usable.length > MAX_FILES) {
    return `Only ${MAX_FILES} resumes can be ranked at a time. Remove ${usable.length - MAX_FILES} to continue.`
  }
  return null
}

function ErrorMessage({ status, onRetry }) {
  if (status.state !== 'error') return null
  return (
    <div className="error-box">
      <p role="alert">{status.message}</p>
      {status.source === 'health' && (
        <button type="button" className="secondary" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

export default function App() {
  const [jobDescription, setJobDescription] = useState('')
  const [jobMissing, setJobMissing] = useState(false)
  const [files, setFiles] = useState([])
  const [order, setOrder] = useState('score')
  const [modelAvailable, setModelAvailable] = useState(true)
  const [status, setStatus] = useState(IDLE)
  // The files, ranking and order from before the last removal.
  const [undo, setUndo] = useState(null)
  const [dragging, setDragging] = useState(false)
  const pending = useRef(null)
  const heading = useRef(null)
  const jobField = useRef(null)

  const checkHealth = () =>
    getHealth()
      .then((health) => {
        setModelAvailable(health.model_available)
        setStatus((current) => (current.source === 'health' ? IDLE : current))
      })
      .catch((error) =>
        // A ranking that is running or finished says more about the server than this check.
        setStatus((current) =>
          current.state === 'idle' || current.source === 'health'
            ? { state: 'error', source: 'health', message: error.message }
            : current,
        ),
      )

  useEffect(() => {
    checkHealth()
  }, [])

  // A ranking belongs to the inputs it was made from, so any change clears it.
  const reset = () => {
    pending.current?.abort()
    setStatus(IDLE)
  }

  const addFiles = (added) => {
    if (added.length === 0) return
    reset()
    setUndo(null)
    setFiles((current) => {
      const byName = new Map(current.map((file) => [file.name, file]))
      added.forEach((file) => byName.set(file.name, file))
      return [...byName.values()]
    })
  }

  // The whole page accepts files: a near miss would otherwise open the file and lose the input.
  useEffect(() => {
    const hasFiles = (event) => event.dataTransfer?.types.includes('Files')
    const over = (event) => {
      if (!hasFiles(event)) return
      event.preventDefault()
      setDragging(true)
    }
    const leave = (event) => {
      if (event.relatedTarget === null) setDragging(false)
    }
    const drop = (event) => {
      if (!hasFiles(event)) return
      event.preventDefault()
      setDragging(false)
      addFiles([...event.dataTransfer.files])
    }
    window.addEventListener('dragover', over)
    window.addEventListener('dragleave', leave)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragover', over)
      window.removeEventListener('dragleave', leave)
      window.removeEventListener('drop', drop)
    }
  }, [])

  const changeJobDescription = (text) => {
    reset()
    setJobDescription(text)
    if (text.trim() !== '') setJobMissing(false)
    // Removed files can still come back, but their ranking was for the old description.
    setUndo((current) => current && { ...current, status: IDLE })
  }

  // The button that was pressed disappears, so keyboard focus moves to the list heading.
  const replaceFiles = (change) => {
    flushSync(() => {
      reset()
      change()
    })
    heading.current?.focus({ preventScroll: true })
  }

  const removeFiles = (next, message) =>
    replaceFiles(() => {
      setUndo({ message, files, order, status: status.state === 'done' ? status : IDLE })
      setFiles(next)
    })

  const undoRemoval = () =>
    replaceFiles(() => {
      setFiles(undo.files)
      setOrder(undo.order)
      setStatus(undo.status)
      setUndo(null)
    })

  const loadSamples = (count) =>
    replaceFiles(() => {
      if (jobDescription.trim() === '') setJobDescription(sampleJobDescription)
      setJobMissing(false)
      setUndo(null)
      setFiles(createSampleFiles(count))
    })

  const usable = files.filter((file) => fileProblem(file) === null)

  const submit = async (event) => {
    event.preventDefault()
    if (status.state === 'loading' || files.length === 0) return
    if (jobDescription.trim() === '') {
      setJobMissing(true)
      jobField.current.focus()
      return
    }
    const problem = filesProblem(usable)
    if (problem) {
      setStatus({ state: 'error', source: 'files', message: problem })
      return
    }
    const controller = new AbortController()
    pending.current = controller
    setUndo(null)
    setStatus({ state: 'loading' })
    try {
      const ranking = await rankResumes({
        jobDescription,
        // A combined ranking also holds the keyword and meaning scores, so one request is enough.
        method: modelAvailable ? 'hybrid' : 'bm25',
        files: usable,
        signal: controller.signal,
      })
      if (controller.signal.aborted) return
      moveRows(() => {
        if (controller.signal.aborted) return
        setOrder('score')
        setStatus({ state: 'done', ranking })
      })
      heading.current?.focus({ preventScroll: true })
    } catch (error) {
      if (!controller.signal.aborted) {
        setStatus({ state: 'error', source: 'ranking', message: error.message })
      }
    }
  }

  const errorMessage = <ErrorMessage status={status} onRetry={checkHealth} />
  const atLimit = jobDescription.length >= MAX_DESCRIPTION_CHARS

  return (
    <form className={dragging ? 'page dragging' : 'page'} noValidate onSubmit={submit}>
      <header>
        <div className="bar">
          <h1>Contextual Matching</h1>
          <p className="quiet">Rank resumes against a job description, by keywords and by meaning</p>
          <ThemeControl />
        </div>
      </header>

      {!modelAvailable && (
        <p className="model-status">
          <Mark kind="keyword" />
          <span>Keywords only: the fine-tuned model is not installed. See models/README.md.</span>
        </p>
      )}

      <div className="columns">
        <div className="job">
          <label htmlFor="job">Job description</label>
          <textarea
            id="job"
            ref={jobField}
            maxLength={MAX_DESCRIPTION_CHARS}
            value={jobDescription}
            placeholder="Paste it here"
            aria-required="true"
            aria-invalid={jobMissing}
            aria-describedby={jobMissing ? 'job-error' : atLimit ? 'job-limit' : undefined}
            onChange={(event) => changeJobDescription(event.target.value)}
          />
          {jobMissing && (
            <p id="job-error" className="field-error" role="alert">
              Add a job description to rank against.
            </p>
          )}
          {atLimit && (
            <p id="job-limit" role="status">
              This is the limit of {MAX_DESCRIPTION_CHARS.toLocaleString('en')} characters. Anything
              after it was cut off.
            </p>
          )}
        </div>

        <main aria-busy={status.state === 'loading'}>
          <div className={undo ? 'undo' : undefined}>
            <p role="status">{undo?.message}</p>
            {undo && (
              <button type="button" className="secondary" onClick={undoRemoval}>
                Undo
              </button>
            )}
          </div>
          {files.length === 0 ? (
            <EmptyList
              headingRef={heading}
              error={errorMessage}
              onAdd={addFiles}
              onSamples={loadSamples}
            />
          ) : (
            <ResumeList
              headingRef={heading}
              files={files}
              usableCount={usable.length}
              ranking={status.state === 'done' ? status.ranking : null}
              order={order}
              loading={status.state === 'loading'}
              failed={status.source === 'ranking'}
              error={errorMessage}
              hint={hintFor({ status, usable })}
              onAdd={addFiles}
              onRemove={(name) =>
                removeFiles(
                  files.filter((file) => file.name !== name),
                  `Removed ${name}.`,
                )
              }
              onClear={() =>
                removeFiles(
                  [],
                  files.length === 1 ? 'Removed 1 resume.' : `Removed ${files.length} resumes.`,
                )
              }
              onOrder={(next) => moveRows(() => setOrder(next))}
            />
          )}
        </main>
      </div>
    </form>
  )
}
