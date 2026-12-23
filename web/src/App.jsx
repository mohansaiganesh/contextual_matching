import { useEffect, useRef, useState } from 'react'
import { getHealth, rankResumes } from './api.js'
import ResumePicker from './ResumePicker.jsx'
import Results from './Results.jsx'
import { createSampleFiles, sampleJobDescription } from './samples.js'

const METHODS = [
  { id: 'hybrid', name: 'Combined', detail: 'Keywords and meaning', needsModel: true },
  { id: 'dense', name: 'Meaning', detail: 'Fine-tuned DPR model', needsModel: true },
  { id: 'bm25', name: 'Keywords', detail: 'BM25 word matching', needsModel: false },
]

export default function App() {
  const [jobDescription, setJobDescription] = useState('')
  const [files, setFiles] = useState([])
  const [method, setMethod] = useState('hybrid')
  const [modelAvailable, setModelAvailable] = useState(true)
  const [status, setStatus] = useState({ state: 'idle' })
  const pending = useRef(null)

  useEffect(() => {
    getHealth()
      .then((health) => {
        setModelAvailable(health.model_available)
        if (!health.model_available) setMethod('bm25')
      })
      .catch((error) => setStatus({ state: 'error', message: error.message }))
  }, [])

  // A ranking belongs to the inputs it was made from, so any change clears it.
  const reset = () => {
    pending.current?.abort()
    setStatus({ state: 'idle' })
  }

  const addFiles = (added) => {
    reset()
    setFiles((current) => {
      const byName = new Map(current.map((file) => [file.name, file]))
      added.forEach((file) => byName.set(file.name, file))
      return [...byName.values()]
    })
  }

  const loadSamples = () => {
    reset()
    setJobDescription(sampleJobDescription)
    setFiles(createSampleFiles())
  }

  const submit = async (event) => {
    event.preventDefault()
    const controller = new AbortController()
    pending.current = controller
    setStatus({ state: 'loading' })
    try {
      const ranking = await rankResumes({
        jobDescription,
        method,
        files,
        signal: controller.signal,
      })
      setStatus({ state: 'done', ranking })
    } catch (error) {
      if (error.name !== 'AbortError') setStatus({ state: 'error', message: error.message })
    }
  }

  const loading = status.state === 'loading'
  const ready = jobDescription.trim() !== '' && files.length > 0

  return (
    <div className="page">
      <header>
        <div>
          <h1>Contextual Matching</h1>
          <p>Rank resumes against a job description by keywords and by meaning.</p>
        </div>
        <button type="button" className="secondary" onClick={loadSamples}>
          Load samples
        </button>
      </header>

      <main>
        <form onSubmit={submit}>
          <div className="field">
            <div className="field-head">
              <h2>
                <label htmlFor="job">Job description</label>
              </h2>
            </div>
            <textarea
              id="job"
              rows={11}
              maxLength={20000}
              value={jobDescription}
              placeholder="Paste the job description"
              onChange={(event) => {
                reset()
                setJobDescription(event.target.value)
              }}
            />
          </div>

          <ResumePicker
            files={files}
            onAdd={addFiles}
            onRemove={(name) => {
              reset()
              setFiles((current) => current.filter((file) => file.name !== name))
            }}
          />

          <fieldset>
            <legend>Match by</legend>
            <div className="methods">
              {METHODS.map(({ id, name, detail, needsModel }) => (
                <label key={id}>
                  <input
                    type="radio"
                    name="method"
                    value={id}
                    checked={method === id}
                    disabled={needsModel && !modelAvailable}
                    onChange={() => {
                      reset()
                      setMethod(id)
                    }}
                  />
                  <span>
                    <strong>{name}</strong>
                    <span className="hint">{detail}</span>
                  </span>
                </label>
              ))}
            </div>
            {!modelAvailable && (
              <p className="hint">
                The fine-tuned model is not installed, so only keywords are available. See
                models/README.md.
              </p>
            )}
          </fieldset>

          <button type="submit" className="primary" disabled={!ready || loading}>
            {loading ? 'Ranking…' : 'Rank resumes'}
          </button>
        </form>

        <section aria-live="polite" aria-busy={loading}>
          {status.state === 'idle' && (
            <p className="placeholder">
              {ready
                ? 'Ready to rank.'
                : 'Add a job description and at least three resumes, or load the samples.'}
            </p>
          )}
          {loading && (
            <p className="placeholder">
              Comparing {files.length} {files.length === 1 ? 'resume' : 'resumes'}. The first run
              also loads the model.
            </p>
          )}
          {status.state === 'error' && (
            <p className="error" role="alert">
              {status.message}
            </p>
          )}
          {status.state === 'done' && <Results ranking={status.ranking} />}
        </section>
      </main>
    </div>
  )
}
