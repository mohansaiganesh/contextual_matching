const KEY = 'marks'

/** What the reader can change, by its name in `standard` of an explained resume. */
export const RANGES = {
  match_limit: { min: 0.4, max: 0.8 },
  least_effect: { min: 0.05, max: 1 },
  most_marked: { min: 1, max: 20, whole: true },
}

function isAllowed(name, value) {
  const range = Object.hasOwn(RANGES, name) ? RANGES[name] : null
  if (!range || !Number.isFinite(value) || (range.whole && !Number.isInteger(value))) return false
  return value >= range.min && value <= range.max
}

/** The choices in a stored text, without any that are broken or out of range. */
export function parseChoices(text) {
  try {
    const entries = Object.entries(JSON.parse(text) ?? {})
    return Object.fromEntries(entries.filter(([name, value]) => isAllowed(name, value)))
  } catch {
    return {}
  }
}

/** `choices` with one more, and without those that equal the standard value. */
export function withChoice(choices, standard, name, value) {
  const entries = Object.entries({ ...choices, [name]: value })
  return Object.fromEntries(entries.filter(([key, chosen]) => chosen !== standard[key]))
}

// Storage can be blocked. The choices then last until the page is reloaded.
let current

export function readChoices() {
  if (current) return current
  try {
    current = parseChoices(localStorage.getItem(KEY))
  } catch {
    current = {}
  }
  return current
}

export function storeChoices(choices) {
  current = choices
  try {
    if (Object.keys(choices).length === 0) localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, JSON.stringify(choices))
  } catch {
    // See above.
  }
}

/** For each effect, 2 if its sentence is marked strongly, 1 if it is marked and 0 if not. */
export function strengths(effects, { least_effect, strong_effect, most_marked }) {
  const strongest = effects
    .map((effect, at) => ({ effect, at }))
    .filter(({ effect }) => effect > 0 && effect >= least_effect)
    .sort((a, b) => b.effect - a.effect)
    .slice(0, most_marked)
  const marked = effects.map(() => 0)
  for (const { effect, at } of strongest) marked[at] = effect >= strong_effect ? 2 : 1
  return marked
}

/**
 * Applies the limits to an explained resume. Its passages get a `strength`. Those of the job get the closest passage of the resume as `nearest`: null if it is
 * below the limit, undefined if the model did not compare them.
 */
export function applyLimits({ job, passages }, limits) {
  const marked = strengths(
    passages.map(({ effect }) => effect),
    limits,
  )
  return {
    job: job.map(({ text, compared, nearest, similarity }) => ({
      text,
      similarity,
      nearest: compared && similarity !== null ? leadsTo(nearest, similarity, limits) : undefined,
    })),
    passages: passages.map(({ text }, at) => ({ text, strength: marked[at] })),
  }
}

const leadsTo = (nearest, similarity, { match_limit }) =>
  similarity >= match_limit ? nearest : null

/**
 * Gives a job sentence and the resume sentence it leads to the same number, in the order of the job.
 * Job sentences that lead to the same one share its number. They also get its strength, so that both
 * look alike. Each passage gets its position as `at`.
 */
export function numberPairs({ job, passages }) {
  const order = [...new Set(job.map(({ nearest }) => nearest ?? null))].filter((at) => at !== null)
  const numberOf = (at) => (order.includes(at) ? order.indexOf(at) + 1 : undefined)
  return {
    job: job.map((one, at) => ({
      ...one,
      at,
      number: numberOf(one.nearest),
      strength: passages[one.nearest]?.strength ?? 0,
    })),
    passages: passages.map((one, at) => ({ ...one, at, number: numberOf(at) })),
  }
}

/** Two decimals, rounded down, so that a number below a limit never looks equal to it. */
export const roundedDown = (number) => (Math.floor(number * 100 + 1e-9) / 100).toFixed(2)
