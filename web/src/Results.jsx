const METHOD_NAMES = { hybrid: 'Combined', dense: 'Meaning', bm25: 'Keywords' }

function Score({ label, value }) {
  if (value === null) return null
  return (
    <div className="score">
      <span>{label}</span>
      <span className="track" aria-hidden="true">
        <span style={{ width: `${Math.max(0, value) * 100}%` }} />
      </span>
      <span className="number">{value.toFixed(2)}</span>
    </div>
  )
}

export default function Results({ ranking }) {
  const { method, results, notices, skipped } = ranking
  const messages = [...notices, ...skipped.map((message) => `Skipped ${message}`)]
  return (
    <>
      <div className="field-head">
        <h2>Ranking</h2>
        <span className="hint">
          {METHOD_NAMES[method]}, {results.length} {results.length === 1 ? 'resume' : 'resumes'}
        </span>
      </div>
      {messages.length > 0 && (
        <ul className="notices">
          {messages.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      )}
      <ol className="results">
        {results.map((resume) => (
          <li key={resume.rank}>
            <span className="rank">{resume.rank}</span>
            <div className="result-body">
              <div className="result-head">
                <h3>{resume.name}</h3>
                <span className="total number">{resume.score.toFixed(2)}</span>
              </div>
              {method === 'hybrid' && (
                <>
                  <Score label="Keywords" value={resume.keyword_score} />
                  <Score label="Meaning" value={resume.semantic_score} />
                </>
              )}
            </div>
          </li>
        ))}
      </ol>
      <p className="hint">
        Scores compare these resumes with each other: the best one gets 1.00. They are not a
        percentage match, and adding or removing a resume can change them.
      </p>
    </>
  )
}
