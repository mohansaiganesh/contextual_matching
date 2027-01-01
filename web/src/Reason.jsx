import Eye from './Eye.jsx'
import { Mark } from './ScoreScale.jsx'

const NAMED = 5

function keywordText(words) {
  if (words.length === 0) return 'No useful word of the job description is in this resume.'
  const named = words.slice(0, NAMED).map(({ word }) => word)
  const more = words.length - named.length
  return `Mostly from ${named.join(', ')}${more > 0 ? ` and ${more} more` : ''}.`
}

const times = (count) => (count === 1 ? 'once' : count === 2 ? 'twice' : `${count} times`)

const wordText = ({ shown, job, resume }) =>
  `“${shown}” is in the job description ${times(job)} and in the resume ${times(resume)}.`

const pairText = ({ number, resume }) =>
  resume === 1
    ? `To the model, job sentence ${number} is the closest to this resume sentence.`
    : `To the model, job sentence ${number} is the closest to ${resume} resume sentences.`

const MEANING_TEXT = {
  loading: 'Finding the sentences that raise it most…',
  found:
    'The blue sentences raise it most, by estimate. Their numbers often lead to the wrong job sentence.',
  hidden: 'The sentences that raise it most are hidden.',
  none: 'No single sentence stands out.',
}

function Line({ kind, name, score, shown, onSwitch, children }) {
  return (
    <div className="reason-line">
      <button type="button" aria-pressed={shown} onClick={() => onSwitch(kind)}>
        <Mark kind={kind} />
        {name}
        <span className="reason-score">{score.toFixed(2)}</span>
        <Eye open={shown} />
      </button>
      {children}
    </div>
  )
}

/**
 * Where the two scores of a resume come from. Each button shows or hides the marks in the text.
 * `selected` says what is selected there, and how often it is in each text.
 */
export default function Reason({ result, meaning, shown, selected, onSwitch }) {
  const { keyword_score: keyword, semantic_score: semantic, words } = result
  const state = meaning.state === 'found' && !shown.meaning ? 'hidden' : meaning.state
  return (
    <div className="reason" role="group" aria-label="Why it ranks here">
      {keyword !== null && (
        <Line
          kind="keyword"
          name="Keywords"
          score={keyword}
          shown={shown.keyword}
          onSwitch={onSwitch}
        >
          <p role="status">{selected?.word ? wordText(selected) : keywordText(words)}</p>
        </Line>
      )}
      {semantic !== null && (
        <Line
          kind="meaning"
          name="Meaning"
          score={semantic}
          shown={shown.meaning}
          onSwitch={onSwitch}
        >
          <p role="status" className={meaning.state === 'error' ? 'field-error' : undefined}>
            {selected?.number
              ? pairText(selected)
              : (meaning.message ?? MEANING_TEXT[state])}
          </p>
        </Line>
      )}
      <details>
        <summary>How to read this</summary>
        <p className="quiet">
          Press a marked word or sentence to find it in the other text. Capitals, punctuation and
          filler words such as “and” do not count as keywords, but “test” and “tests” are different
          words.
          {semantic !== null &&
            ' Darker blue sentences raise the meaning score more. The number of a blue sentence ' +
              'leads to the job sentence that the model finds closest.'}
        </p>
      </details>
    </div>
  )
}
