// BM25 scores can be negative on very small sets, so positions are kept on the line.
const place = (value) => Math.min(1, Math.max(0, value)) * 100

export function Mark({ kind }) {
  return <span className={`mark ${kind}`} aria-hidden="true" />
}

/** A line from 0 to 1. The bar between the marks shows how far the two methods disagree. */
export default function ScoreScale({ keyword, semantic }) {
  const marks = [
    { kind: 'keyword', value: keyword },
    { kind: 'meaning', value: semantic },
  ].filter(({ value }) => value !== null)
  const places = marks.map(({ value }) => place(value))
  const start = Math.min(...places)

  return (
    <div className="scale" aria-hidden="true">
      <div className="scale-line">
        <span
          className="scale-gap"
          style={{ left: `${start}%`, width: `${Math.max(...places) - start}%` }}
        />
        {marks.map(({ kind, value }) => (
          <span key={kind} className="scale-mark" style={{ left: `${place(value)}%` }}>
            <Mark kind={kind} />
          </span>
        ))}
      </div>
    </div>
  )
}
