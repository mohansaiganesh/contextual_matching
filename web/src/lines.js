const BULLET = /^\s*[-–—•*●▪◦‣·]\s/
const HEADING_LENGTH = 40

const joined = (passages) => passages.map(({ text }) => text).join('')

/**
 * A guess: a short line in capitals, or with a colon at the end. `alone` says that nothing is right
 * above it. The text of a PDF has no empty lines, so there a line of capitals needs only letters, and
 * enough of them not to be the end of a list such as "AWS, SQL".
 */
function isHeading(text, alone) {
  const line = text.trim()
  if (line.length > HEADING_LENGTH) return false
  if (alone && line.endsWith(':')) return true
  if (line !== line.toUpperCase()) return false
  return alone ? /\p{L}{2}/u.test(line) : /^\p{L}[\p{L} &/]{4,}:?$/u.test(line)
}

/** One passage per line, for a text without marks. */
export const plainPassages = (text) =>
  text.split(/(?<=\n)/).map((line) => ({ text: line, strength: 0 }))

/**
 * Groups passages into the lines they form, with the kind of each line: 'bullet', 'heading' or none.
 * A passage is never cut, except that spaces after its line break go to the next line, which they
 * indent. Joined, the lines are still exactly the original text.
 */
export function groupLines(passages) {
  const lines = []
  let line = []
  for (const passage of passages) {
    const [, text, indent] = passage.text.match(/^([^]*\n)([^\S\n]*)$/) ?? []
    if (text === undefined) {
      line.push(passage)
      continue
    }
    lines.push([...line, { ...passage, text }])
    line = indent ? [{ text: indent, strength: 0 }] : []
  }
  if (line.length > 0) lines.push(line)

  let alone = true
  return lines.map((one) => {
    const text = joined(one)
    const kind = BULLET.test(text) ? 'bullet' : isHeading(text, alone) ? 'heading' : undefined
    alone = text.trim() === '' || /\n\s*\n$/.test(text)
    return { passages: one, kind }
  })
}
