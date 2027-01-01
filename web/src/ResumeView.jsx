import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { explainResume, readStoredFile, readStoredText, readText } from './api.js'
import Cross from './Cross.jsx'
import FileName from './FileName.jsx'
import { isPdf, isStored, isText } from './files.js'
import { plainPassages } from './lines.js'
import MarkedText from './MarkedText.jsx'
import { applyLimits, numberPairs, readChoices, storeChoices, withChoice } from './marks.js'
import Reason from './Reason.jsx'
import { countWord } from './words.js'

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

/** What the server found out about the two texts. Nothing to do without a meaning score. */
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
        if (!signal.aborted) setMeaning({ state: 'done', found })
      })
      .catch((error) => !signal.aborted && setMeaning({ state: 'error', message: error.message }))
    return () => controller.abort()
  }, [file, jobDescription])
  return meaning
}

/** Both texts with the marks that the limits leave, and how many there are. */
function markedTexts(found, limits) {
  const { job, passages } = numberPairs(applyLimits(found, limits))
  return {
    // Sending a form turns every line break into two characters.
    job: trimPassages(job.map((one) => ({ ...one, text: one.text.replaceAll('\r\n', '\n') }))),
    passages: trimPassages(passages),
    counts: {
      compared: job.filter(({ nearest }) => nearest !== undefined).length,
      linked: job.filter(({ nearest }) => nearest != null).length,
      marked: passages.filter(({ strength }) => strength > 0).length,
    },
  }
}

const unmarked = (passages) => passages.map(({ text }) => ({ text, strength: 0 }))

const sameMark = (a, b) =>
  a !== null && a.word === b.word && a.number === b.number && a.sentence === b.sentence

/** In a small window only one of the two texts shows, and this flips to the other one. */
function SideSwitch({ side, onChange }) {
  return (
    <div className="side-switch">
      <div className="segments" role="group" aria-label="Text to show">
        <button type="button" aria-pressed={side === 'job'} onClick={() => onChange('job')}>
          Job description
        </button>
        <button type="button" aria-pressed={side === 'resume'} onClick={() => onChange('resume')}>
          Resume
        </button>
      </div>
    </div>
  )
}

/**
 * The job description beside the resume, with marks that show what matches. In a small window the
 * styles show only the one that `side` names.
 */
function Comparison({ file, text, reason }) {
  const { found, ...progress } = useMeaning(file, reason)
  const [choices, setChoices] = useState(readChoices)
  const limits = useMemo(() => found && { ...found.standard, ...choices }, [found, choices])
  const marked = useMemo(() => found && markedTexts(found, limits), [found, limits])
  const meaning = marked ? { state: marked.counts.marked > 0 ? 'found' : 'none' } : progress
  const [shown, setShown] = useState({ keyword: true, meaning: true })
  const [selected, setSelected] = useState(null)
  const [side, setSide] = useState('resume')
  // How far each text was scrolled when the other one took its place.
  const places = useRef({})
  const pair = useRef(null)
  const jobPane = useRef(null)
  const resumePane = useRef(null)
  const reasonLines = useRef(null)
  const { result, jobDescription } = reason
  const spelled = new Map(result.words.map(({ word }) => [word.toLowerCase(), word]))
  const keywords = shown.keyword ? new Set(spelled.keys()) : NO_WORDS
  const visible = shown.meaning ? (passages) => passages : unmarked
  const job = visible(marked?.job ?? plainPassages(jobDescription.trim()))
  const resume = visible(marked?.passages ?? plainPassages(text))
  // Looked up again each time, because it depends on the limit.
  const sentence = job.find(({ at }) => at !== undefined && at === selected?.sentence)

  useEffect(() => {
    // So that the arrow keys scroll the resume, unless something else was chosen meanwhile.
    const dialog = resumePane.current.closest('dialog')
    if (document.activeElement?.matches('.close') || document.activeElement === dialog) {
      resumePane.current.focus({ preventScroll: true })
    }
  }, [])

  /** How far the start of the texts is above the visible part. Less than 0 while it is in view. */
  const scrolled = () =>
    pair.current.parentElement.getBoundingClientRect().top -
    pair.current.getBoundingClientRect().top

  const turnTo = (next) => {
    places.current[side] = scrolled()
    flushSync(() => setSide(next))
  }

  /** Each text comes back where it was left. At its start, the switch stays where it was pressed. */
  const flip = (next) => {
    if (next === side) return
    turnTo(next)
    const left = places.current[next]
    const place = left > 0 ? left : Math.min(places.current[side], 0)
    pair.current.parentElement.scrollTop += place - scrolled()
  }

  const select = (mark, from) => {
    if (sameMark(selected, mark)) {
      setSelected(null)
      return
    }
    flushSync(() => setSelected(mark))
    const other = from === jobPane ? resumePane : jobPane
    const focused = from.current.contains(document.activeElement)
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const partner = other.current.querySelector('[data-selected]')
    if (partner) turnTo(other === jobPane ? 'job' : 'resume')
    const flipped = from.current.getClientRects().length === 0
    // The mark that was pressed is gone, and the keyboard goes on in the text that shows.
    if (flipped && focused) other.current.focus({ preventScroll: true })
    // Without a partner, only the text above says so. In a small window it can be out of view.
    const target = partner ?? reasonLines.current
    target.scrollIntoView({
      block: partner ? 'center' : 'nearest',
      behavior: calm || flipped ? 'auto' : 'smooth',
    })
  }

  /** A number leads to the one job sentence that has it, or to all of them. */
  const selectInResume = (mark) => {
    const having = job.filter(({ number }) => number !== undefined && number === mark.number)
    select(having.length === 1 ? { sentence: having[0].at } : mark, resumePane)
  }

  const choose = (next) => {
    storeChoices(next)
    setChoices(next)
    // Other sentences get other numbers.
    setSelected((now) => (now?.number === undefined ? now : null))
  }

  const described = selected && {
    ...selected,
    nearest: sentence?.nearest,
    similarity: sentence?.similarity,
    shown: spelled.get(selected.word),
    job: selected.word
      ? countWord(jobDescription, selected.word)
      : job.filter(({ number }) => number === selected.number).length,
    resume: selected.word && countWord(text, selected.word),
  }
  return (
    <div className="view-body">
      <Reason
        ref={reasonLines}
        result={result}
        meaning={meaning}
        shown={shown}
        selected={described}
        limits={limits}
        counts={marked?.counts}
        changed={Object.keys(choices).length > 0}
        onChange={(name, value) => choose(withChoice(choices, found.standard, name, value))}
        onReset={() => choose({})}
        onSwitch={(kind) => {
          setSelected(null)
          setShown((now) => ({ ...now, [kind]: !now[kind] }))
        }}
      />
      <div ref={pair} className="view-pair" data-side={side}>
        <SideSwitch side={side} onChange={flip} />
        <section ref={jobPane} className="view-paper" aria-label="Job description" tabIndex={0}>
          <h3>Job description</h3>
          <p>
            <MarkedText
              passages={job}
              keywords={keywords}
              selected={selected}
              outlined={selected?.sentence}
              onSelect={(mark) => select(mark, jobPane)}
              controls
            />
          </p>
        </section>
        <section ref={resumePane} className="view-paper" aria-label="Resume" tabIndex={0}>
          <h3>Resume</h3>
          <p>
            <MarkedText
              passages={resume}
              keywords={keywords}
              selected={selected}
              outlined={sentence?.nearest ?? undefined}
              onSelect={selectInResume}
            />
          </p>
        </section>
      </div>
    </div>
  )
}

/** `reason` holds the result of a ranking and its job description. Without it, nothing is marked. */
function ResumeText({ file, reason }) {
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
  if (reason) return <Comparison file={file} text={content.text} reason={reason} />
  return (
    <div className="view-paper">
      <p>
        <MarkedText passages={plainPassages(content.text)} keywords={NO_WORDS} />
      </p>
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
 * One resume in full. After a ranking it is text beside the job description, or in turn with it in a
 * small window, with marks that show why it ranks there. A PDF keeps its layout if the browser can
 * show it, after a ranking on request.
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

  const kinds = ['view', pages && 'pages', reason && 'compare']
  return (
    <dialog
      ref={dialog}
      className={kinds.filter(Boolean).join(' ')}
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
