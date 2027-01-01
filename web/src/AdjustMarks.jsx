import { useId, useRef, useState } from 'react'
import { RANGES } from './marks.js'
import NumberField from './NumberField.jsx'

const MOST_OPTIONS = [3, 6, 10, 20]

function Slider({ ref, label, name, step, value, shown, note, onChange }) {
  const id = useId()
  const { min, max } = RANGES[name]
  return (
    <div className="adjust-line">
      <label htmlFor={id}>{label}</label>
      <input
        ref={ref}
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        aria-valuetext={shown}
        aria-describedby={`${id}-note`}
        onChange={(event) => onChange(name, Number(event.target.value))}
        // Enter would otherwise submit the form, which ranks again.
        onKeyDown={(event) => event.key === 'Enter' && event.preventDefault()}
      />
      <span className="adjust-value">{shown}</span>
      <p id={`${id}-note`} className="quiet">
        {note}
      </p>
    </div>
  )
}

/**
 * From where on links and blue sentences are shown. `limits` are the values in use, `counts` what
 * they lead to in this resume, and `changed` says whether one differs from the standard value.
 */
export default function AdjustMarks({ limits, counts, changed, disabled, onChange, onReset }) {
  const first = useRef(null)
  // The number field keeps what is typed in it, so a reset starts a new one.
  const [resets, setResets] = useState(0)
  if (!limits) return <p className="quiet">The blue sentences are not there yet.</p>
  return (
    <fieldset className="adjust" disabled={disabled} aria-label="Adjust the marks">
      <Slider
        ref={first}
        label="Match limit"
        name="match_limit"
        step={0.01}
        value={limits.match_limit}
        shown={limits.match_limit.toFixed(2)}
        note={`${counts.linked} of ${counts.compared} job sentences lead to a resume sentence`}
        onChange={onChange}
      />
      <Slider
        label="Least effect of a blue sentence"
        name="least_effect"
        step={0.05}
        value={limits.least_effect}
        shown={`${Math.round(limits.least_effect * 100)}% of the strongest`}
        note={counts.marked === 1 ? '1 sentence is blue' : `${counts.marked} sentences are blue`}
        onChange={onChange}
      />
      <div className="adjust-line">
        <span>Most blue sentences</span>
        <div className="adjust-number">
          <NumberField
            key={resets}
            label="Most blue sentences"
            value={limits.most_marked}
            options={MOST_OPTIONS}
            max={RANGES.most_marked.max}
            onChange={(value) => onChange('most_marked', value)}
            onEnter={() => {}}
          />
          {changed && (
            <button
              type="button"
              className="secondary"
              onClick={() => {
                onReset()
                setResets((count) => count + 1)
                // This button disappears.
                first.current.focus()
              }}
            >
              Use standard values
            </button>
          )}
        </div>
      </div>
      <p className="quiet">
        {disabled
          ? 'Show Meaning to change these.'
          : 'A lower match limit shows more unrelated sentences. Weak blue sentences are often chance.'}
      </p>
    </fieldset>
  )
}
