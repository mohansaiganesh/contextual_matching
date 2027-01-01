const count = (number) => `${number.toLocaleString('en')} ${number === 1 ? 'resume' : 'resumes'}`

function text({ shown, hidden, left }) {
  if (left) return `${count(shown)} without a match for your keywords`
  if (hidden === 0) return 'Every resume fits your keywords'
  if (shown === 0) return `No resume fits your keywords, ${count(hidden)} hidden`
  return `${count(hidden)} hidden by your keywords`
}

/**
 * How many resumes the keywords leave out, and the way to see them. `left` says that the list shows
 * those now, and `hidden` is how many are not in it.
 */
export default function HiddenLine({ shown, hidden, left, onSwitch }) {
  return (
    <div className="hidden-line">
      <p role="status">{text({ shown, hidden, left })}</p>
      {(left || hidden > 0) && (
        <button type="button" className="secondary" onClick={() => onSwitch(!left)}>
          {left ? 'Show matches' : 'Show hidden'}
        </button>
      )}
    </div>
  )
}
