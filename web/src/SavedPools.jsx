import { useState } from 'react'

const number = (value) => value.toLocaleString('en')

export const poolSize = ({ total }) => `${number(total)} ${total === 1 ? 'resume' : 'resumes'}`

export const deletedOn = ({ expires_at: expires }) =>
  expires === null
    ? 'kept until you delete it'
    : `deleted on ${new Date(expires * 1000).toLocaleDateString('en', { day: 'numeric', month: 'long' })}`

/** The pools on the server, to open one, and a field to make another. */
export default function SavedPools({ pools, onOpen, onCreate }) {
  const [name, setName] = useState('')
  const [missing, setMissing] = useState(false)
  const create = () => {
    if (name.trim() === '') setMissing(true)
    else onCreate(name.trim())
  }
  return (
    <section className="saved" aria-labelledby="saved-title">
      <h3 id="saved-title">Saved pools</h3>
      <p className="quiet">
        For thousands of resumes. A pool is stored on the server, so that every resume is read only
        once and each new job description is ranked at once.
      </p>
      {pools.length > 0 && (
        <ul className="pools">
          {pools.map((pool) => (
            <li key={pool.id}>
              <button type="button" className="open" onClick={() => onOpen(pool.id)}>
                {pool.name}
              </button>
              <p className="details quiet">
                {poolSize(pool)}, {deletedOn(pool)}
              </p>
            </li>
          ))}
        </ul>
      )}
      <div className="actions">
        <input
          type="text"
          className="pool-name"
          aria-label="Name of the new pool"
          placeholder="Name"
          maxLength={100}
          value={name}
          aria-invalid={missing}
          aria-describedby={missing ? 'pool-name-error' : undefined}
          onChange={(event) => {
            setName(event.target.value)
            setMissing(false)
          }}
          onKeyDown={(event) => {
            if (event.key !== 'Enter') return
            // Enter would otherwise submit the form.
            event.preventDefault()
            create()
          }}
        />
        <button type="button" className="secondary" onClick={create}>
          Create pool
        </button>
      </div>
      {missing && (
        <p id="pool-name-error" className="field-error" role="alert">
          Give the pool a name.
        </p>
      )}
    </section>
  )
}
