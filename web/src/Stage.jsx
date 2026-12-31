import { useEffect, useState } from 'react'
import FileName from './FileName.jsx'
import { readStoredText } from './api.js'
import { isStored, isText, keyOf } from './files.js'
import { placeSheets, RULE } from './stage.js'

// About one printed page.
const EXCERPT_BYTES = 2400

/**
 * The first lines of a resume. The browser cannot read the text of a PDF or DOCX file, but the
 * server knows the text of everything in a saved pool.
 */
function useExcerpt(file) {
  const [excerpt, setExcerpt] = useState('')
  useEffect(() => {
    let current = true
    setExcerpt('')
    if (isStored(file)) {
      readStoredText(file)
        .then((text) => current && setExcerpt(text.slice(0, EXCERPT_BYTES).trim()))
        .catch(() => {})
    } else if (isText(file)) {
      file
        .slice(0, EXCERPT_BYTES)
        .text()
        .then((text) => current && setExcerpt(text.trim()))
        // The sheet still shows the file name.
        .catch(() => {})
    }
    return () => {
      current = false
    }
  }, [isStored(file) ? file.id : file])
  return excerpt
}

function Sheet({ file, place, position, front, active, onActive, onOpen }) {
  const excerpt = useExcerpt(file)
  return (
    <div
      className={`sheet${front ? ' front' : ''}${active ? ' active' : ''}`}
      style={{ '--across': place.across, '--size': place.size }}
      onMouseEnter={() => onActive(keyOf(file))}
      onMouseLeave={() => onActive(null)}
      onClick={() => onOpen(file)}
    >
      <div className="sheet-shadow" />
      <div className="paper">
        <p className="paper-name">
          {position && <span className="paper-position">{position}</span>}
          <span>
            <FileName name={file.name} />
          </span>
        </p>
        <p className="paper-text">
          {isStored(file) || isText(file) ? excerpt : file.name.split('.').pop().toUpperCase()}
        </p>
      </div>
    </div>
  )
}

function Floor({ numbered }) {
  return (
    <>
      <div className="floor" />
      {RULE.map(({ score, size }) => (
        <div key={score} className="rule-line" style={{ '--size': size }}>
          {numbered && <span>{score.toFixed(2)}</span>}
        </div>
      ))}
    </>
  )
}

export function EmptyStage() {
  return (
    <div className="stage" aria-hidden="true">
      <Floor numbered />
      <div className="scene">
        <div className="sheet" style={{ '--across': 0.5, '--size': 1 }}>
          <div className="paper blank">
            <svg viewBox="0 0 24 24" width="32" height="32">
              <path
                d="M12 15V4m0 0L7.5 8.5M12 4l4.5 4.5M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
        </div>
      </div>
    </div>
  )
}

/**
 * Resumes as sheets of paper: the higher the score, the closer the sheet.
 * Hidden from screen readers because the list next to it says the same.
 */
export default function Stage({ files, rows, order, ranked, active, onActive, onOpen }) {
  const places = placeSheets(rows, order)
  // The best sheet, or the last one before a ranking.
  const front = rows.at(ranked ? 0 : -1)?.file
  const positions = new Map(rows.map(({ file, position }) => [keyOf(file), position]))
  return (
    <div className="stage" aria-hidden="true">
      <Floor numbered={ranked} />
      {ranked && <p className="stage-caption">Closer means a higher score</p>}
      {/* Shadows of crowded sheets add up, so each one gets lighter. */}
      <div className="scene" style={{ '--shadow-share': Math.min(1, 8 / rows.length) }}>
        {/* In the order of `files`: moving an element would cut off its transition. */}
        {files
          .filter((file) => places.has(keyOf(file)))
          .map((file) => (
            <Sheet
              key={keyOf(file)}
              file={file}
              place={places.get(keyOf(file))}
              position={positions.get(keyOf(file))}
              front={file === front}
              active={active === keyOf(file)}
              onActive={onActive}
              onOpen={onOpen}
            />
          ))}
      </div>
    </div>
  )
}
