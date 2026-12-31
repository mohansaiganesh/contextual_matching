import { isKeyword, splitWord } from './words.js'

// The space after a passage stays outside its mark, so that no line ends in a colored gap.
const splitEnd = (text) => [text.trimEnd(), text.slice(text.trimEnd().length)]

function Words({ text, keywords }) {
  if (keywords.size === 0) return text
  const parts = []
  let plain = ''
  for (const part of text.split(/(\s+)/)) {
    const [before, word, after] = splitWord(part)
    if (isKeyword(word, keywords)) {
      parts.push(plain + before)
      parts.push(
        <mark key={parts.length} className="keyword">
          {word}
        </mark>,
      )
      plain = after
    } else {
      plain += part
    }
  }
  return [...parts, plain]
}

/** The text of a resume. Marks the words in `keywords` and the passages that have a strength. */
export default function MarkedText({ passages, keywords }) {
  return passages.map(({ text, strength }, index) => {
    if (!strength) return <Words key={index} text={text} keywords={keywords} />
    const [sentence, space] = splitEnd(text)
    return (
      <span key={index}>
        <mark className={strength > 1 ? 'meaning strong' : 'meaning'}>
          <Words text={sentence} keywords={keywords} />
        </mark>
        {space}
      </span>
    )
  })
}
