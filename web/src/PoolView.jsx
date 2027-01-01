import { useEffect, useState } from 'react'
import { keyOf } from './files.js'
import { canHide } from './filters.js'
import HiddenLine from './HiddenLine.jsx'
import { listResumes, PAGE } from './pools.js'
import { ColumnNames, FileButton, Footnote, OrderControl, Row } from './ResumeList.jsx'
import { reasonFor } from './ranking.js'
import ResumeView from './ResumeView.jsx'
import { deletedOn, poolSize } from './SavedPools.jsx'
import { Mark } from './ScoreScale.jsx'
import Stage from './Stage.jsx'

const number = (value) => value.toLocaleString('en')
const resumes = (value) => `${number(value)} ${value === 1 ? 'resume' : 'resumes'}`

/** How far uploading and reading are. Both share one bar. */
function Progress({ pool, upload }) {
  const unsent = upload?.active ? upload.total - upload.sent : 0
  if (unsent === 0 && pool.waiting === 0) return null
  const done = pool.ready + pool.failed
  const all = pool.total + unsent
  return (
    <div className="progress">
      <progress value={done} max={all} aria-label="Resumes read" />
      <p className="quiet">
        {number(done)} of {resumes(all)} read
        {pool.ready > 0 && '. You can already rank these.'}
      </p>
    </div>
  )
}

function DeleteControl({ pool, onDelete }) {
  const [asking, setAsking] = useState(false)
  if (!asking) {
    return (
      <button type="button" className="secondary" onClick={() => setAsking(true)}>
        Delete pool
      </button>
    )
  }
  return (
    <>
      <button type="button" className="secondary danger" onClick={onDelete}>
        Delete {resumes(pool.total)} for good
      </button>
      <button type="button" className="secondary" autoFocus onClick={() => setAsking(false)}>
        Keep
      </button>
    </>
  )
}

function Failed({ pool }) {
  const [rows, setRows] = useState([])
  const [open, setOpen] = useState(false)
  useEffect(() => {
    if (!open) return undefined
    let current = true
    listResumes(pool.id, 0, true)
      .then((latest) => current && setRows(latest))
      .catch(() => {})
    return () => {
      current = false
    }
  }, [open, pool.id, pool.failed])
  if (pool.failed === 0) return null
  return (
    <details className="failed" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{resumes(pool.failed)} cannot be ranked</summary>
      <ul>
        {rows.map(({ file }) => (
          <li key={file.id}>
            {file.name}: <span className="problem">{file.problem}</span>
          </li>
        ))}
      </ul>
      {pool.failed > rows.length && rows.length > 0 && (
        <p className="quiet">These are the first {rows.length}.</p>
      )}
    </details>
  )
}

/** Uploads that ended without a new resume in the pool. */
function uploadNote(upload) {
  if (!upload || upload.active) return ''
  const notes = []
  if (upload.duplicates > 0) notes.push(`${resumes(upload.duplicates)} were already in the pool.`)
  if (upload.skipped > 0)
    notes.push(`${number(upload.skipped)} files were too large or not a TXT, PDF or DOCX file.`)
  return notes.join(' ')
}

/** A saved pool: like the resume list, but it shows one page of a list that is on the server. */
export default function PoolView({
  headingRef,
  state,
  error,
  onRank,
  onOrder,
  onSwitch,
  onMore,
  onDelete,
  onResumeDeleted,
}) {
  const { pool, view, order, upload, ranking: loading } = state
  const [active, setActive] = useState(null)
  const [viewed, setViewed] = useState(null)
  const { rows, ranking } = view
  const onStage = rows.filter(({ file }) => !file.problem).slice(0, PAGE)
  // In a fixed order, because moving a sheet in the page would cut off its movement.
  const files = onStage.map((row) => row.file).sort((a, b) => a.id - b.id)
  const added = ranking ? pool.ready - ranking.total - ranking.hidden : 0
  const filtered = ranking !== null && canHide(ranking.filters)
  const canRank = pool.ready > 0
  const empty = pool.total === 0 && !upload?.active
  return (
    <>
      <div className="list-top">
        <div className="list-head">
          <div>
            <h2 ref={headingRef} tabIndex={-1}>
              {pool.name}
              {ranking && <span className="visually-hidden">, ranked</span>}
            </h2>
            <p className="quiet">
              {poolSize(pool)}, {deletedOn(pool)}
            </p>
          </div>
          <div className="actions">
            <FileButton className={empty ? 'primary' : 'secondary'} onAdd={state.add}>
              Add files
            </FileButton>
            <button type="button" className="secondary" onClick={state.close}>
              Close
            </button>
          </div>
        </div>
        <Progress pool={pool} upload={upload} />
        <div className="toolbar">
          {!ranking && canRank && (
            <button type="submit" className="primary" aria-disabled={loading}>
              {loading && <span className="spinner" aria-hidden="true" />}
              {loading ? 'Ranking…' : `Rank ${resumes(pool.ready)}`}
            </button>
          )}
          {ranking?.method === 'hybrid' && <OrderControl order={order} onOrder={onOrder} />}
          {ranking?.method === 'bm25' && (
            <p className="only">
              <Mark kind="keyword" /> Ordered by keywords
            </p>
          )}
          {added > 0 && (
            <button type="button" className="secondary" onClick={onRank}>
              Rank again with {number(added)} more
            </button>
          )}
          <p className="quiet" role="status">
            {empty
              ? 'Drop resumes anywhere on the page. They are stored on the server.'
              : uploadNote(upload)}
          </p>
          {error}
          {upload?.rest.length > 0 && (
            <button type="button" className="secondary" onClick={() => state.add(upload.rest)}>
              Send the other {number(upload.rest.length)} again
            </button>
          )}
        </div>
        {filtered && (
          <HiddenLine
            shown={ranking.total}
            hidden={ranking.hidden}
            left={ranking.left}
            onSwitch={onSwitch}
          />
        )}
      </div>

      <Stage
        files={files}
        rows={onStage}
        order={order}
        ranked={ranking !== null}
        active={active}
        onActive={setActive}
        onOpen={setViewed}
      />

      <div className="list-body">
        {ranking?.notices.map((notice) => (
          <p key={notice} className="notice">
            {notice}
          </p>
        ))}
        {ranking && rows.length > 0 && <ColumnNames method={ranking.method} order={order} />}
        {rows.length > 0 && (
          <ol className={ranking ? 'resumes pooled scored' : 'resumes pooled'}>
            {rows.map((row, index) => (
              <Row
                key={keyOf(row.file)}
                row={row}
                order={order}
                filters={ranking?.filters}
                ranked={ranking !== null}
                active={active === keyOf(row.file)}
                // Only the first page slides: the browser takes a picture of every row that does.
                transitionName={index < PAGE ? `resume-${row.file.id}` : undefined}
                onActive={setActive}
                onOpen={setViewed}
              />
            ))}
          </ol>
        )}
        {state.hasMore && (
          <div className="more">
            <button type="button" className="secondary" onClick={onMore}>
              Show {PAGE} more
            </button>
            <p className="quiet">
              {number(rows.length)} of {number(ranking?.total ?? pool.total)} shown
            </p>
          </div>
        )}
        <Failed pool={pool} />
        {ranking && <Footnote filtered={ranking.hidden > 0} />}
        <div className="actions pool-end">
          <DeleteControl pool={pool} onDelete={onDelete} />
        </div>
      </div>

      {viewed && (
        <ResumeView
          file={viewed}
          reason={ranking && reasonFor(viewed, rows, ranking)}
          onClose={() => setViewed(null)}
          onDelete={async () => {
            await state.removeResume(viewed)
            setViewed(null)
            onResumeDeleted()
          }}
        />
      )}
    </>
  )
}
