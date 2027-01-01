// Keywords that decide which resumes the list shows. What counts as a match is decided on the
// server, in retrieval/filters.py.

export const FIELDS = [
  { id: 'must', name: 'Must have' },
  { id: 'nice', name: 'Nice to have' },
  { id: 'exclude', name: 'Exclude' },
]

// The same limits as the API (src/contextual_matching/api.py).
export const MAX_KEYWORDS = 20
const MAX_KEYWORD_CHARS = 100

export const NO_FILTERS = { must: [], nice: [], exclude: [] }
export const NO_DRAFTS = { must: '', nice: '', exclude: '' }

export const hasFilters = (filters) => FIELDS.some(({ id }) => filters[id].length > 0)

/** Whether these can leave a resume out. A nice-to-have never does. */
export const canHide = ({ must, exclude }) => must.length > 0 || exclude.length > 0

/** With the keywords in `text`, which commas separate. The same one again is left out. */
export function addKeywords(filters, field, text) {
  const found = [...filters[field]]
  for (const part of text.split(',')) {
    // As the server writes it.
    const keyword = part.trim().replace(/\s+/g, ' ').slice(0, MAX_KEYWORD_CHARS).trim()
    const known = found.some((other) => other.toLowerCase() === keyword.toLowerCase())
    if (keyword !== '' && !known && found.length < MAX_KEYWORDS) found.push(keyword)
  }
  return found.length === filters[field].length ? filters : { ...filters, [field]: found }
}

export const removeKeyword = (filters, field, keyword) => ({
  ...filters,
  [field]: filters[field].filter((other) => other !== keyword),
})

/** With what was typed but not added yet, which would otherwise be ignored without a word. */
export const addDrafts = (filters, drafts) =>
  FIELDS.reduce((all, { id }) => addKeywords(all, id, drafts[id]), filters)

/** What resumes are ranked by: the job description or, without one, the wanted keywords. */
export const rankedBy = (jobDescription, filters) =>
  jobDescription.trim() === '' ? [...filters.must, ...filters.nice].join(', ') : jobDescription

const matches = ({ missing, excluded }) => missing.length === 0 && excluded.length === 0

/** What a row says about the keywords: why it is left out, or how many it has. */
export function checkText(check, filters) {
  if (!check) return ''
  if (!matches(check)) {
    const reasons = []
    if (check.missing.length > 0) reasons.push(`Missing ${check.missing.join(', ')}`)
    if (check.excluded.length > 0) reasons.push(`Has ${check.excluded.join(', ')}`)
    return reasons.join('. ')
  }
  const wanted = filters.nice.length
  if (wanted === 0) return ''
  if (check.lacking.length === 0) return 'Has every nice-to-have'
  const names = wanted === 1 ? 'nice-to-have' : 'nice-to-haves'
  return `${wanted - check.lacking.length} of ${wanted} ${names}, missing ${check.lacking.join(', ')}`
}

/**
 * The ranked rows that fit the keywords or, with `left`, those that do not, numbered again, and how
 * many are on the other side. Files that were not ranked stay with those that fit.
 */
export function splitRows(rows, left) {
  const ranked = rows.filter((row) => row.result)
  const fitting = ranked.filter(({ check }) => !check || matches(check))
  const others = ranked.filter((row) => !fitting.includes(row))
  const shown = (left ? others : fitting).map((row, index) => ({ ...row, position: index + 1 }))
  return {
    rows: left ? shown : [...shown, ...rows.filter((row) => !row.result)],
    shown: shown.length,
    hidden: ranked.length - shown.length,
  }
}

/** For each field in use, the keywords that a resume has and those that it lacks. */
export function checklist(check, filters) {
  const has = { must: check.missing, nice: check.lacking }
  return FIELDS.filter(({ id }) => filters[id].length > 0).map(({ id, name }) => {
    const found = filters[id].filter((keyword) =>
      id === 'exclude' ? check.excluded.includes(keyword) : !has[id].includes(keyword),
    )
    return { id, name, found, missing: filters[id].filter((keyword) => !found.includes(keyword)) }
  })
}
