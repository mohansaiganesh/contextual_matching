import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { checkResumes, getHealth, rankResumes } from './api.js'
import { fileProblem, MAX_FILES, mergeFiles } from './files.js'
import { addDrafts, hasFilters, NO_DRAFTS, NO_FILTERS, rankedBy } from './filters.js'
import KeywordFilters from './KeywordFilters.jsx'
import ResumeList, { EmptyList } from './ResumeList.jsx'
import { createSampleFiles, sampleJobDescription } from './samples.js'
import { Mark } from './ScoreScale.jsx'
import PoolView from './PoolView.jsx'
import ThemeControl from './ThemeControl.jsx'
import { usePool } from './usePool.js'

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
  if (usable.length > MAX_FILES) {
    return `Up to ${MAX_FILES} resumes are ranked without being stored. More are saved in a pool on the server, which is deleted after 30 days.`
  }
  if (usable.length < MIN_KEYWORD_RESUMES) return 'Keyword matching needs at least three resumes.'
  return ''
}

/** What stops these files from being ranked, or null. */
function filesProblem(usable) {
  if (usable.length === 0)
    return 'None of these files can be ranked. Add a TXT, PDF or DOCX resume.'
  return null
}

function ErrorMessage({ status, onRetry }) {
  if (status.state !== 'error') return null
  return (
    <div className="error-box">
      <p role="alert">{status.message}</p>
      {(status.source === 'health' || status.source === 'keywords') && (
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
  const [filters, setFilters] = useState(NO_FILTERS)
  const [drafts, setDrafts] = useState(NO_DRAFTS)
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

  const pool = usePool({ show: moveRows })
  const { pool: openPool } = pool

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
    if (openPool) {
      pool.add(added)
      return
    }
    reset()
    setUndo(null)
    setFiles((current) => mergeFiles(current, added))
  }

  // The listeners below stay the same, so they need the latest version.
  const latestAddFiles = useRef(addFiles)
  latestAddFiles.current = addFiles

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
      latestAddFiles.current([...event.dataTransfer.files])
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
    pool.clearRanking()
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

  // After the next render, because the heading may only appear with it.
  const [headingCalls, setHeadingCalls] = useState(0)
  const focusHeading = () => setHeadingCalls((count) => count + 1)
  useEffect(() => {
    if (headingCalls > 0) heading.current?.focus({ preventScroll: true })
  }, [headingCalls])

  const savePool = async (name, resumes) => {
    if (!(await pool.create(name, resumes))) return
    reset()
    setUndo(null)
    setFiles([])
    focusHeading()
  }

  /** What to rank by. Without a job description, the keywords take its place. */
  const wantedWith = (wanted) => {
    const byKeywords = jobDescription.trim() === ''
    return {
      query: rankedBy(jobDescription, wanted),
      byKeywords,
      // A combined ranking also holds the keyword and meaning scores, so one request is enough.
      method: modelAvailable && !byKeywords ? 'hybrid' : 'bm25',
      filters: wanted,
    }
  }

  /**
   * Rank the files, or only compare them with the filters if `ranking` is still right. Returns
   * whether the result is on the page, and not out of date already.
   */
  const rankFiles = async (wanted, ranking = null) => {
    pending.current?.abort()
    const controller = new AbortController()
    const { signal } = controller
    pending.current = controller
    const [result, checked] = await Promise.all([
      ranking ??
        rankResumes({
          jobDescription: wanted.query,
          method: wanted.method,
          files: usable,
          signal,
        }),
      hasFilters(wanted.filters)
        ? checkResumes({ filters: wanted.filters, files: usable, signal })
        : null,
    ]).catch((error) => {
      if (signal.aborted) return []
      throw error
    })
    if (signal.aborted) return false
    moveRows(() => {
      if (signal.aborted) return
      if (!ranking) setOrder('score')
      setStatus({
        state: 'done',
        ranking: result,
        rankedFor: wanted,
        checked: checked && { ...checked, filters: wanted.filters },
      })
    })
    return true
  }

  /** The list follows the keywords: it is ranked again only if they stand in for the job. */
  const followFilters = async () => {
    const wanted = wantedWith(filters)
    if (openPool) {
      const { order: nextOrder } = pool
      if (wanted.query === '') pool.clearRanking()
      else await pool.rank(wanted, { nextOrder })
    } else if (wanted.query === '') {
      reset()
    } else {
      const same = status.rankedFor.query === wanted.query
      try {
        await rankFiles(wanted, same ? status.ranking : null)
      } catch (error) {
        setStatus((now) => ({ ...now, problem: error.message }))
      }
    }
  }
  const followed = openPool ? pool.view.ranking?.filters : status.rankedFor?.filters
  useEffect(() => {
    if (followed && followed !== filters) followFilters()
  }, [filters, followed])

  const submit = async (event) => {
    event?.preventDefault()
    if (
      openPool
        ? pool.ranking || openPool.ready === 0
        : status.state === 'loading' || files.length === 0
    )
      return
    if (!openPool && usable.length > MAX_FILES) {
      savePool(
        `Resumes of ${new Date().toLocaleDateString('en', { day: 'numeric', month: 'long' })}`,
        usable,
      )
      return
    }
    const current = addDrafts(filters, drafts)
    setFilters(current)
    setDrafts(NO_DRAFTS)
    const wanted = wantedWith(current)
    if (wanted.query === '') {
      setJobMissing(true)
      jobField.current.focus()
      return
    }
    if (openPool) {
      await pool.rank(wanted)
      heading.current?.focus({ preventScroll: true })
      return
    }
    const problem = filesProblem(usable)
    if (problem) {
      setStatus({ state: 'error', source: 'files', message: problem })
      return
    }
    setUndo(null)
    setStatus({ state: 'loading' })
    try {
      if (await rankFiles(wanted)) heading.current?.focus({ preventScroll: true })
    } catch (error) {
      setStatus({ state: 'error', source: 'ranking', message: error.message })
    }
  }

  const keywordProblem = status.problem && {
    state: 'error',
    source: 'keywords',
    message: status.problem,
  }
  const errorMessage = (
    <ErrorMessage
      status={
        pool.error
          ? { state: 'error', source: 'pool', message: pool.error }
          : (keywordProblem ?? status)
      }
      onRetry={keywordProblem ? followFilters : checkHealth}
    />
  )
  const also = (openPool ? pool.view.ranking?.also : status.checked?.also) ?? {}
  /** The ranking of the open pool with another order, page or side of the filters. */
  const rankAgain = (change) => {
    const { left } = pool.view.ranking
    return pool.rank(wantedWith(filters), { nextOrder: pool.order, left, ...change })
  }
  const nothingToRankBy = jobMissing && rankedBy(jobDescription, filters) === ''
  const atLimit = jobDescription.length >= MAX_DESCRIPTION_CHARS

  return (
    <form className={dragging ? 'page dragging' : 'page'} noValidate onSubmit={submit}>
      <header>
        <div className="bar">
          <h1>Contextual Matching</h1>
          <p className="quiet">
            Rank resumes against a job description, by keywords and by meaning
          </p>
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
            aria-invalid={nothingToRankBy}
            aria-describedby={nothingToRankBy ? 'job-error' : atLimit ? 'job-limit' : undefined}
            onChange={(event) => changeJobDescription(event.target.value)}
          />
          {nothingToRankBy && (
            <p id="job-error" className="field-error" role="alert">
              Add a job description or keywords to rank by.
            </p>
          )}
          {atLimit && (
            <p id="job-limit" role="status">
              This is the limit of {MAX_DESCRIPTION_CHARS.toLocaleString('en')} characters. Anything
              after it was cut off.
            </p>
          )}
          <KeywordFilters
            filters={filters}
            drafts={drafts}
            also={also}
            onChange={setFilters}
            onDrafts={setDrafts}
          />
        </div>

        <main aria-busy={status.state === 'loading' || pool.ranking}>
          <div className={undo ? 'undo' : undefined}>
            <p role="status">{undo?.message}</p>
            {undo && (
              <button type="button" className="secondary" onClick={undoRemoval}>
                Undo
              </button>
            )}
          </div>
          {openPool ? (
            <PoolView
              // Another pool starts without the open resume and questions of the last one.
              key={openPool.id}
              headingRef={heading}
              state={pool}
              error={errorMessage}
              onRank={() => submit()}
              onOrder={(nextOrder) => rankAgain({ nextOrder })}
              onMore={() => (pool.view.ranking ? rankAgain({ more: true }) : pool.showMore())}
              onSwitch={(left) => rankAgain({ left })}
              onDelete={async () => {
                if (await pool.remove()) focusHeading()
              }}
              onResumeDeleted={focusHeading}
            />
          ) : files.length === 0 ? (
            <EmptyList
              headingRef={heading}
              error={errorMessage}
              onAdd={addFiles}
              onSamples={loadSamples}
              pools={pool.pools}
              onOpenPool={async (id) => {
                if (await pool.open(id)) focusHeading()
              }}
              onCreatePool={(name) => savePool(name, [])}
            />
          ) : (
            <ResumeList
              headingRef={heading}
              files={files}
              usableCount={usable.length}
              ranking={status.state === 'done' ? status.ranking : null}
              rankedFor={status.rankedFor}
              checked={status.checked ?? null}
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
              onSwitch={moveRows}
            />
          )}
        </main>
      </div>
    </form>
  )
}
