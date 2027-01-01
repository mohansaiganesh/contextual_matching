import { useId, useRef } from 'react'
import Cross from './Cross.jsx'
import { addKeywords, FIELDS, MAX_KEYWORDS, removeKeyword } from './filters.js'

function KeywordField({ field, keywords, draft, also, onDraft, onAdd, onRemove }) {
  const input = useRef(null)
  const id = useId()
  const full = keywords.length >= MAX_KEYWORDS
  return (
    <div className="keyword-field">
      <label htmlFor={id}>{field.name}</label>
      <input
        id={id}
        ref={input}
        type="text"
        autoComplete="off"
        value={draft}
        aria-describedby={full ? `${id}-full` : 'keywords-hint'}
        onChange={(event) => {
          const { value } = event.target
          const end = value.lastIndexOf(',')
          if (end >= 0) onAdd(value.slice(0, end))
          onDraft(value.slice(end + 1))
        }}
        onKeyDown={(event) => {
          // An empty field lets Enter start the ranking, as in any form.
          if (event.key !== 'Enter' || event.nativeEvent.isComposing || draft.trim() === '') return
          event.preventDefault()
          onAdd(draft)
          onDraft('')
        }}
      />
      {full && (
        <p id={`${id}-full`} className="quiet" role="status">
          {MAX_KEYWORDS} keywords is the limit.
        </p>
      )}
      {keywords.length > 0 && (
        <ul aria-label={field.name}>
          {keywords.map((keyword) => (
            <li key={keyword}>
              <button
                type="button"
                className="secondary"
                aria-label={`Remove ${keyword}`}
                title="Remove"
                onClick={() => {
                  onRemove(keyword)
                  input.current.focus()
                }}
              >
                {keyword}
                <Cross />
              </button>
              {also[keyword] && <span className="quiet">also {also[keyword].join(', ')}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/**
 * Keywords that decide which resumes the list shows. `drafts` is what is typed but not added yet.
 * `also` holds the other names that the server takes for the same keyword, once it has looked.
 * `onChange` gets a function that turns the latest filters into the new ones.
 */
export default function KeywordFilters({ filters, drafts, also, onChange, onDrafts }) {
  return (
    <fieldset className="keywords">
      <legend>Filter by keywords</legend>
      <p id="keywords-hint" className="quiet">
        Press Enter after each one. “Java or Kotlin” accepts either.
      </p>
      {FIELDS.map((field) => (
        <KeywordField
          key={field.id}
          field={field}
          keywords={filters[field.id]}
          draft={drafts[field.id]}
          also={also}
          onDraft={(text) => onDrafts({ ...drafts, [field.id]: text })}
          onAdd={(text) => onChange((now) => addKeywords(now, field.id, text))}
          onRemove={(keyword) => onChange((now) => removeKeyword(now, field.id, keyword))}
        />
      ))}
    </fieldset>
  )
}
