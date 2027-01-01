import { groupLines } from './lines.js'
import { isKeyword, splitWord } from './words.js'

// The space after a passage stays outside its mark, so that no line ends in a colored gap.
const splitEnd = (text) => [text.trimEnd(), text.slice(text.trimEnd().length)]

/** Pressing a mark selects it. Selecting text with the mouse does not. */
const press = (select) => (event) => {
  event.stopPropagation()
  if (window.getSelection().isCollapsed) select()
}

/** What makes a mark a button for the keyboard. */
const asButton = (select, pressed, label) => ({
  role: 'button',
  tabIndex: 0,
  'aria-pressed': pressed,
  'aria-label': label,
  onKeyDown: (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return
    event.preventDefault()
    select()
  },
})

/**
 * A text with marks: the words in `keywords`, and the passages that have a strength. A passage with
 * a `number` belongs to those with the same number in the other text. Headings and list items look
 * like that.
 *
 * `selected` is `{ word }`, `{ number }` or null. With `controls`, the keyboard can select too. One
 * of the two texts needs that, because the other one has the same words and numbers.
 */
export default function MarkedText({ passages, keywords, selected, onSelect, controls }) {
  // A word is one stop for the Tab key, however often it is in the text.
  const reachable = new Set()

  const words = (text) => {
    if (keywords.size === 0) return text
    const parts = []
    let plain = ''
    for (const part of text.split(/(\s+)/)) {
      const [before, shown, after] = splitWord(part)
      if (!isKeyword(shown, keywords)) {
        plain += part
        continue
      }
      const word = shown.toLowerCase()
      const active = selected?.word === word
      const select = () => onSelect({ word })
      const button = controls && !reachable.has(word) && asButton(select, active)
      reachable.add(word)
      parts.push(
        plain + before,
        <mark
          key={parts.length}
          className="keyword"
          data-selected={active || undefined}
          onClick={press(select)}
          {...button}
        >
          {shown}
        </mark>,
      )
      plain = after
    }
    return [...parts, plain]
  }

  const passage = ({ text, strength, number }, index) => {
    if (!strength) return <span key={index}>{words(text)}</span>
    const [sentence, space] = splitEnd(text)
    const active = number !== undefined && selected?.number === number
    const select = () => onSelect({ number })
    const button = controls && asButton(select, active, `${number}: show in the resume`)
    return (
      <span key={index}>
        <mark
          className={strength > 1 ? 'meaning strong' : 'meaning'}
          data-selected={active || undefined}
          onClick={number === undefined ? undefined : press(select)}
        >
          {number !== undefined && (
            <span className="pair" {...button}>
              {number}
            </span>
          )}
          {words(sentence)}
        </mark>
        {space}
      </span>
    )
  }

  return groupLines(passages).map((line, index) => (
    <span key={index} className={line.kind ? `line ${line.kind}` : 'line'}>
      {line.passages.map(passage)}
    </span>
  ))
}
