import { useRef, useState } from 'react'
import Cross from './Cross.jsx'
import FileName from './FileName.jsx'
import { canHide, checkText, splitRows } from './filters.js'
import { ACCEPTED, fileProblem, formatSize, keyOf, MAX_FILE_MB, MAX_FILES } from './files.js'
import HiddenLine from './HiddenLine.jsx'
import NumberField from './NumberField.jsx'
import { buildRows, generalNotices, ORDERS, reasonFor } from './ranking.js'
import ResumeView from './ResumeView.jsx'
import SavedPools from './SavedPools.jsx'
import { MAX_SAMPLES, SAMPLE_COUNTS } from './samples.js'
import ScoreScale, { Mark } from './ScoreScale.jsx'
import Stage, { EmptyStage } from './Stage.jsx'

const MARKS = { keyword_score: 'keyword', semantic_score: 'meaning' }

// More rows than this are shown on request.
const PAGE = 50

const count = (number) => `${number.toLocaleString('en')} ${number === 1 ? 'resume' : 'resumes'}`

export function FileButton({ className, children, onAdd }) {
  const input = useRef(null)
  return (
    <>
      <button type="button" className={className} onClick={() => input.current.click()}>
        {children}
      </button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept={ACCEPTED}
        onChange={(event) => {
          onAdd([...event.target.files])
          event.target.value = ''
        }}
      />
    </>
  )
}

function Value({ kind, label, value }) {
  if (value === null) return null
  return (
    <span className="value">
      <Mark kind={kind} />
      <span className="visually-hidden">{label} </span>
      {value.toFixed(2)}
    </span>
  )
}

export function Row({
  row,
  order,
  filters,
  ranked,
  loading,
  active,
  transitionName,
  onActive,
  onOpen,
  onRemove,
}) {
  const { file, result, position, skipped, check } = row
  const problem = skipped ?? fileProblem(file)
  const waiting = loading && !problem
  const keywords = filters ? checkText(check, filters) : ''
  return (
    <li
      className={active ? 'active' : undefined}
      style={{ viewTransitionName: transitionName }}
      onMouseEnter={() => onActive(keyOf(file))}
      onMouseLeave={() => onActive(null)}
      onFocus={() => onActive(keyOf(file))}
      onBlur={() => onActive(null)}
    >
      <span className="position">{waiting ? <span className="placeholder" /> : position}</span>
      <div className="resume">
        <h3>
          {fileProblem(file) ? (
            <FileName name={file.name} />
          ) : (
            <button
              type="button"
              className="open"
              aria-haspopup="dialog"
              onClick={() => onOpen(file)}
            >
              <FileName name={file.name} />
            </button>
          )}
        </h3>
        <p className="details">
          {result && (
            <>
              <Value kind="keyword" label="Keywords" value={result.keyword_score} />
              <Value kind="meaning" label="Meaning" value={result.semantic_score} />
            </>
          )}
          <span className="quiet">{formatSize(file.size)}</span>
        </p>
        {keywords && <p className="row-check">{keywords}</p>}
        {problem && (
          <p className="problem">
            {ranked ? 'Not ranked' : 'Cannot be ranked'}: {problem}
          </p>
        )}
      </div>
      {waiting && (
        <>
          <div className="scale">
            <span className="placeholder" />
          </div>
          <span className="score">
            <span className="placeholder" />
          </span>
        </>
      )}
      {result && (
        <>
          <ScoreScale keyword={result.keyword_score} semantic={result.semantic_score} />
          <span className="score">
            <span className="visually-hidden">Score </span>
            {result[order].toFixed(2)}
          </span>
        </>
      )}
      {onRemove && (
        <button
          type="button"
          className="remove"
          aria-label={`Remove ${file.name}`}
          title="Remove"
          onClick={() => onRemove(file.name)}
        >
          <Cross />
        </button>
      )}
    </li>
  )
}

export function OrderControl({ order, onOrder }) {
  return (
    <div className="orders" role="group" aria-labelledby="order-label">
      <span id="order-label">Order by</span>
      <div className="segments">
        {ORDERS.map(({ id, name }) => (
          <button key={id} type="button" aria-pressed={order === id} onClick={() => onOrder(id)}>
            {MARKS[id] && <Mark kind={MARKS[id]} />}
            {name}
          </button>
        ))}
      </div>
    </div>
  )
}

export function ColumnNames({ method, order }) {
  return (
    <div className="column-names" aria-hidden="true">
      <span className="name-resume">Resume</span>
      <span className="name-scale">
        <span>0</span>
        <span>1</span>
      </span>
      <span className="name-score">
        {method === 'bm25' ? 'Keywords' : ORDERS.find(({ id }) => id === order).name}
      </span>
    </div>
  )
}

export function Footnote({ filtered }) {
  return (
    <div className="footnote">
      <p>
        Scores compare these resumes with each other: the best one gets 1.00. They are not a
        percentage match, and adding or removing a resume can change them.
        {filtered && ' Hidden resumes still count, so the best one in this list can have less.'}
      </p>
      <p>This has not been checked for bias. Do not use it to make hiring decisions.</p>
    </div>
  )
}

export function EmptyList({
  headingRef,
  error,
  onAdd,
  onSamples,
  pools,
  onOpenPool,
  onCreatePool,
}) {
  const [sampleCount, setSampleCount] = useState(SAMPLE_COUNTS[0])
  return (
    <>
      <div className="list-top">
        <h2 ref={headingRef} tabIndex={-1}>
          Drop resumes here
        </h2>
        <p className="quiet">
          TXT, PDF or DOCX, up to {MAX_FILE_MB} MB each. Up to {MAX_FILES} are ranked without being
          stored.
        </p>
        {error}
        <div className="actions">
          <FileButton className="primary" onAdd={onAdd}>
            Choose files
          </FileButton>
        </div>
        {SAMPLE_COUNTS.length > 0 && (
          <div className="actions samples">
            <NumberField
              label="Number of made-up resumes"
              value={sampleCount}
              options={SAMPLE_COUNTS}
              max={MAX_SAMPLES}
              onChange={setSampleCount}
              onEnter={onSamples}
            />
            <button type="button" className="secondary" onClick={() => onSamples(sampleCount)}>
              Try it with made-up resumes
            </button>
          </div>
        )}
      </div>
      <EmptyStage />
      <div className="list-body">
        <SavedPools pools={pools} onOpen={onOpenPool} onCreate={onCreatePool} />
        <dl>
          <div>
            <dt>
              <Mark kind="keyword" /> Keywords
            </dt>
            <dd>Finds the words of the job description in a resume.</dd>
          </div>
          <div>
            <dt>
              <Mark kind="meaning" /> Meaning
            </dt>
            <dd>
              Finds similar experience described in other words, using a fine-tuned DPR model.
            </dd>
          </div>
        </dl>
      </div>
    </>
  )
}

function rankLabel({ loading, failed, usableCount }) {
  if (usableCount > MAX_FILES) return `Save ${count(usableCount)} in a pool`
  if (loading) return 'Ranking…'
  if (failed) return 'Try again'
  return usableCount === 0 ? 'Rank resumes' : `Rank ${count(usableCount)}`
}

export default function ResumeList({
  headingRef,
  files,
  usableCount,
  ranking,
  rankedFor,
  checked,
  order,
  loading,
  failed,
  error,
  hint,
  onAdd,
  onRemove,
  onClear,
  onOrder,
  onSwitch,
}) {
  // The file whose row or sheet is pointed at, to show which two belong together.
  const [active, setActive] = useState(null)
  // The file that is open in full.
  const [viewed, setViewed] = useState(null)
  const [shown, setShown] = useState(PAGE)
  // The check whose hidden resumes are shown. Another one starts with the resumes that fit.
  const [leftOf, setLeftOf] = useState(null)
  const left = checked !== null && leftOf === checked
  const split = splitRows(buildRows(files, ranking, order, checked?.checks), left)
  const rows = ranking ? split.rows : buildRows(files, null)
  const onStage = rows.filter((row) => (ranking ? row.result : fileProblem(row.file) === null))
  const notices = ranking ? generalNotices(files, ranking) : []
  const reason = viewed && ranking && reasonFor(viewed, rows, rankedFor)
  return (
    <>
      <div className="list-top">
        <div className="list-head">
          <h2 ref={headingRef} tabIndex={-1}>
            {count(files.length)}
            {ranking && <span className="visually-hidden">, ranked</span>}
          </h2>
          <div className="actions">
            <FileButton className="secondary" onAdd={onAdd}>
              Add files
            </FileButton>
            <button type="button" className="secondary" onClick={onClear}>
              Remove all
            </button>
          </div>
        </div>

        <div className="toolbar">
          {!ranking && (
            // Not `disabled` while loading: that would drop keyboard focus.
            <button type="submit" className="primary" aria-disabled={loading}>
              {loading && <span className="spinner" aria-hidden="true" />}
              {rankLabel({ loading, failed, usableCount })}
            </button>
          )}
          {ranking?.method === 'hybrid' && <OrderControl order={order} onOrder={onOrder} />}
          {ranking?.method === 'bm25' && (
            <p className="only">
              <Mark kind="keyword" /> Ordered by keywords
            </p>
          )}
          <p className="quiet" role="status">
            {hint}
          </p>
          {error}
        </div>
        {ranking && checked && canHide(checked.filters) && (
          <HiddenLine
            shown={split.shown}
            hidden={split.hidden}
            left={left}
            onSwitch={(next) => onSwitch(() => setLeftOf(next ? checked : null))}
          />
        )}
      </div>

      <Stage
        files={files}
        rows={onStage.slice(0, MAX_FILES)}
        order={order}
        ranked={ranking !== null}
        active={active}
        onActive={setActive}
        onOpen={setViewed}
      />

      <div className="list-body">
        {notices.map((notice) => (
          <p key={notice} className="notice">
            {notice}
          </p>
        ))}

        {(loading || (ranking && split.shown > 0)) && (
          <ColumnNames method={ranking?.method} order={order} />
        )}
        <ol className={ranking || loading ? 'resumes scored' : 'resumes'}>
          {rows.slice(0, shown).map((row) => (
            <Row
              key={row.file.name}
              row={row}
              order={order}
              filters={checked?.filters}
              ranked={ranking !== null}
              loading={loading}
              active={active === row.file.name}
              transitionName={`resume-${files.indexOf(row.file)}`}
              onActive={setActive}
              onOpen={setViewed}
              onRemove={(name) => {
                setActive(null)
                onRemove(name)
              }}
            />
          ))}
        </ol>
        {rows.length > shown && (
          <div className="more">
            <button type="button" className="secondary" onClick={() => setShown(shown + PAGE)}>
              Show {PAGE} more
            </button>
            <p className="quiet">
              {shown} of {count(rows.length)} shown
            </p>
          </div>
        )}

        {ranking && <Footnote filtered={split.hidden > 0} />}
      </div>

      {viewed && <ResumeView file={viewed} reason={reason} onClose={() => setViewed(null)} />}
    </>
  )
}
