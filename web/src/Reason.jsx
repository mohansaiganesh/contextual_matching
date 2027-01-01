import AdjustMarks from './AdjustMarks.jsx'
import Checklist from './Checklist.jsx'
import Eye from './Eye.jsx'
import { roundedDown } from './marks.js'
import { Mark } from './ScoreScale.jsx'

const NAMED = 5

function keywordText(words, source) {
  if (words.length === 0) return `No useful word of ${source} is in this resume.`
  const named = words.slice(0, NAMED).map(({ word }) => word)
  const more = words.length - named.length
  return `Mostly from ${named.join(', ')}${more > 0 ? ` and ${more} more` : ''}.`
}

const times = (count) => (count === 1 ? 'once' : count === 2 ? 'twice' : `${count} times`)

const wordText = ({ shown, job, resume }, source) =>
  `“${shown}” is in ${source} ${times(job)} and in the resume ${times(resume)}.`

const sharedText = ({ job }) =>
  `To the model, this is the closest resume sentence to ${job} job sentences. It can still be unrelated.`

const sentenceText = ({ nearest, similarity }, { match_limit }) =>
  nearest === null
    ? 'No resume sentence is clearly close to this job sentence. The closest has ' +
      `${roundedDown(similarity)}, and the limit is ${match_limit.toFixed(2)}.`
    : 'To the model, this is the closest resume sentence. It can still be unrelated. ' +
      `Similarity ${roundedDown(similarity)}.`

const MEANING_TEXT = {
  loading: 'Finding the sentences that raise it most…',
  found: 'The blue sentences raise it most, by estimate.',
  hidden: 'The sentences that raise it most are hidden.',
  none: 'No single sentence stands out.',
}

const NUMBERS_TEXT = ' Numbers join the closest sentences, and are often wrong.'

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
 * `check` and `filters` are for `Checklist`, and `source` names what the resume was ranked by.
 * `selected` says what is selected there, and how often it is in each text. `limits`, `counts` and
 * `changed` are for `AdjustMarks`.
 */
export default function Reason({
  ref,
  result,
  check,
  filters,
  source,
  meaning,
  shown,
  selected,
  limits,
  counts,
  changed,
  onChange,
  onReset,
  onSwitch,
}) {
  const { keyword_score: keyword, semantic_score: semantic, words } = result
  const state = meaning.state === 'found' && !shown.meaning ? 'hidden' : meaning.state
  const numbered = shown.meaning && counts?.linked > 0
  return (
    <div ref={ref} className="reason" role="group" aria-label="Why it ranks here">
      {check && <Checklist check={check} filters={filters} />}
      {keyword !== null && (
        <Line
          kind="keyword"
          name="Keywords"
          score={keyword}
          shown={shown.keyword}
          onSwitch={onSwitch}
        >
          <p role="status">{selected?.word ? wordText(selected, source) : keywordText(words, source)}</p>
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
              ? sharedText(selected)
              : selected?.sentence !== undefined
                ? sentenceText(selected, limits)
                : (meaning.message ?? MEANING_TEXT[state] + (numbered ? NUMBERS_TEXT : ''))}
          </p>
        </Line>
      )}
      <details>
        <summary>How to read this</summary>
        <p className="quiet">
          Press a marked word or sentence to find it in the other text. Capitals, punctuation and
          filler words such as “and” do not count as keywords, but “test” and “tests” are different
          words.
          {check &&
            ' The list above is less strict: there “test” is “tests” and “JS” is “JavaScript”.'}
          {semantic !== null &&
            ' Blue sentences raise the meaning score most, the darker ones more. A number joins a ' +
              'job sentence with the resume sentence that the model finds closest, which can still ' +
              'be unrelated. The two are separate: a match that hardly changes the score has a number ' +
              'but is not blue. A job sentence is blue if the one it leads to is. Press a job ' +
              'sentence to see how similar the two are.'}
        </p>
      </details>
      {semantic !== null && (
        <details>
          <summary>Adjust the marks</summary>
          <AdjustMarks
            limits={limits}
            counts={counts}
            changed={changed}
            disabled={!shown.meaning}
            onChange={onChange}
            onReset={onReset}
          />
        </details>
      )}
    </div>
  )
}
