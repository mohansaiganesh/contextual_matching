// The same rule as in src/contextual_matching/retrieval/words.py.
const START = /^[.,;:!?()[\]{}"'“”‘’\-–—/&|•*]+/
const END = /[.,;:!?()[\]{}"'“”‘’\-–—/&|•*]+$/

/** A word and the punctuation before and after it. */
export function splitWord(text) {
  const before = text.match(START)?.[0] ?? ''
  const rest = text.slice(before.length)
  const after = rest.match(END)?.[0] ?? ''
  return [before, rest.slice(0, rest.length - after.length), after]
}

/** How often the lower-case `keyword` is in a text. */
export const countWord = (text, keyword) => {
  const wanted = new Set([keyword])
  return text.split(/\s+/).filter((part) => isKeyword(splitWord(part)[1], wanted)).length
}

/** Whether `word`, without punctuation, is one of the lower-case `keywords`. */
export const isKeyword = (word, keywords) =>
  // "it" is a filler word, "IT" is a field of work.
  keywords.has(word.toLowerCase()) && (word === 'IT' || word.toLowerCase() !== 'it')
